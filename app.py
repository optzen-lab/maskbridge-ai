"""
MaskBridge - Flaskアプリケーション入口

このWebアプリは、次の流れを確認するためのMVPです。
1. 確度の高い機密情報を強制マスクする
2. 判断が必要な候補を赤表示し、人間が確認する
3. 変換済み文章を外部AI等へ渡せる形にする
4. AI出力内のマスクIDを元情報へ再対応付けする
"""
from __future__ import annotations

from flask import Flask, jsonify, render_template, request

from maskbridge.audit_log import append_event
from maskbridge.config_loader import load_config
from maskbridge.llm_client import run_mock_llm
from maskbridge.pipeline import apply_manual_mask, undo_last_manual_mask, run_initial_mask
from maskbridge.prompt_builder import build_prompt
from maskbridge.remapper import remap_text
from maskbridge.storage import read_mapping, read_text, write_text_if_enabled

app = Flask(__name__)


@app.get("/")
def index():
    """単一ページのデモ画面を表示します。"""
    sample = (
        "ここに変換対象の文章を入力または貼り付けして「マスキング実行」ボタンを押します。\n"
        "この文章自体がサンプルですので、まずは内容を変更せずに「マスキング実行」ボタンを押してください。\n"
        "次に「2.変換プレビュー」を確認して、マスク候補（赤文字）がマスクすべき対象の場合はダブルクリックで変換します。\n"
        "マスク候補以外の部分をマスキングしたい場合は、その範囲をドラッグで選択して「選択範囲をマスク」ボタンを押してください。\n"
        "\n"
        "・自然文形式の場合は文法から自動判定します。\n"
        "例）\n"
        "山田さんは東京都港区在住の会社員です。\n"
        "山田さんの連絡先は、090-1234-5678です。\n"
        "\n"
        "・報告書形式の場合は、項目ラベルを判定して自動判定します。\n"
        "例）\n"
        "鈴木一郎\n"
        "住所：広島県福山市曙9-999\n"
        "電話番号　0901112222\n"
        "メールアドレス ichiro@sample.com\n"
        "家族構成：花子（妻）、次郎（長男）"
    )
    return render_template("index.html", sample=sample)


@app.post("/api/mask")
def api_mask():
    """初期マスキングを実行します。"""
    payload = request.get_json(force=True)
    text = payload.get("text", "")
    dictionary = payload.get("dictionary") or None
    if not text.strip():
        return jsonify({"ok": False, "error": "text is empty"}), 400
    result = run_initial_mask(text, dictionary=dictionary)
    result["ok"] = True
    return jsonify(result)


@app.post("/api/manual-mask")
def api_manual_mask():
    """赤候補またはユーザー選択範囲を、その他マスクとして確定します。"""
    payload = request.get_json(force=True)
    session_id = payload.get("session_id", "")
    selected_text = payload.get("selected_text", "")
    if not session_id:
        return jsonify({"ok": False, "error": "session_id is required"}), 400
    result = apply_manual_mask(session_id, selected_text)
    return jsonify(result)


@app.post("/api/undo-manual")
def api_undo_manual():
    """直前1回分の手動マスクを取り消します。"""
    payload = request.get_json(force=True)
    session_id = payload.get("session_id", "")
    if not session_id:
        return jsonify({"ok": False, "error": "session_id is required"}), 400
    result = undo_last_manual_mask(session_id)
    return jsonify(result)


@app.post("/api/build-prompt")
def api_build_prompt():
    """マスク済み文章を使ってプロンプトを作成します。"""
    payload = request.get_json(force=True)
    session_id = payload.get("session_id", "")
    instruction = payload.get("instruction", "以下の文章を業務向けに要約してください。")
    cfg = load_config()
    policy = cfg["storage_policy"]
    items = read_mapping(policy, session_id)
    masked_text = read_text(policy, session_id, "masked_input")
    prompt = build_prompt(masked_text, items, instruction)
    append_event(policy, session_id, "prompt_built", masked_chars=len(masked_text), mask_items=len(items))
    return jsonify({"ok": True, "prompt": prompt})


@app.post("/api/mock-llm")
def api_mock_llm():
    """APIキーなしで全体の流れを確認するため、モックLLMを実行します。"""
    payload = request.get_json(force=True)
    session_id = payload.get("session_id", "")
    cfg = load_config()
    policy = cfg["storage_policy"]
    masked_text = read_text(policy, session_id, "masked_input")
    prompt = payload.get("prompt", "")
    result = run_mock_llm(prompt, masked_text)
    write_text_if_enabled(policy, session_id, "llm_output_masked", result.output_text)
    append_event(policy, session_id, "llm_response_received", provider=result.provider, model=result.model, response_chars=len(result.output_text))
    return jsonify({"ok": True, "llm_output_masked": result.output_text, "provider": result.provider, "model": result.model})


@app.post("/api/remap")
def api_remap():
    """AI出力内のMASK_* IDを元文字列へ再対応付けします。"""
    payload = request.get_json(force=True)
    session_id = payload.get("session_id", "")
    llm_output = payload.get("llm_output", "")
    cfg = load_config()
    policy = cfg["storage_policy"]
    items = read_mapping(policy, session_id)
    remapped, report = remap_text(llm_output, items)
    write_text_if_enabled(policy, session_id, "llm_output_masked", llm_output)
    write_text_if_enabled(policy, session_id, "remapped_output", remapped)
    append_event(policy, session_id, "remap_completed", unresolved_ids=len(report["unresolved_ids"]), unused_ids=len(report["unused_ids"]))
    return jsonify({"ok": True, "remapped_output": remapped, "report": report})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=True)
