/*
 * MaskBridge - ブラウザ側UI制御
 *
 * 画面操作をできるだけ単純にするため、初期表示では変換プレビューを中心に見せます。
 * 詳細なプロンプト生成・復号操作は、必要な場合だけ表示します。
 */
let currentSessionId = null;

function qs(id) { return document.getElementById(id); }

function updateMappingTable(mapping) {
  const tbody = qs('mappingTable').querySelector('tbody');
  tbody.innerHTML = '';
  for (const item of mapping || []) {
    const tr = document.createElement('tr');
    for (const key of ['mask_id', 'entity_type', 'original', 'source', 'status']) {
      const td = document.createElement('td');
      td.textContent = item[key] || '';
      tr.appendChild(td);
    }
    tbody.appendChild(tr);
  }
}

function applyMaskResult(data) {
  currentSessionId = data.session_id;
  qs('sessionInfo').textContent = `session_id: ${currentSessionId}`;
  qs('review').innerHTML = data.review_html || '';
  qs('maskedText').value = data.masked_text || '';
  updateMappingTable(data.mapping || []);
}

async function postJson(url, payload) {
  const res = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok || data.ok === false) {
    throw new Error(data.error || 'request failed');
  }
  return data;
}

function togglePanel(id, button, showText, hideText) {
  const panel = qs(id);
  panel.classList.toggle('hidden');
  button.textContent = panel.classList.contains('hidden') ? showText : hideText;
}

qs('maskBtn').addEventListener('click', async () => {
  try {
    const data = await postJson('/api/mask', { text: qs('inputText').value });
    applyMaskResult(data);
  } catch (e) { alert(e.message); }
});

// 入力欄だけを消します。セッション情報や変換結果は、次回実行時に上書きされます。
qs('clearInputBtn').addEventListener('click', () => {
  qs('inputText').value = '';
  qs('inputText').focus();
});

qs('toggleMaskedTextBtn').addEventListener('click', (ev) => {
  togglePanel('maskedTextPanel', ev.target, 'LLM渡し用テキストを表示', 'LLM渡し用テキストを隠す');
});

qs('toggleAdvancedBtn').addEventListener('click', (ev) => {
  togglePanel('advancedPanel', ev.target, '詳細操作を表示', '詳細操作を隠す');
});

// 変換後のプレーンテキストをクリップボードへ送ります。
// review領域のHTMLではなく、実際に外部へ渡すためのテキストをコピーします。
qs('copyMaskedTextBtn').addEventListener('click', async () => {
  const text = qs('maskedText').value || '';
  if (!text) return alert('先にマスキングを実行してください。');
  try {
    await navigator.clipboard.writeText(text);
    alert('変換文をクリップボードへコピーしました。');
  } catch (e) {
    // 古いブラウザ向けの簡易フォールバックです。
    qs('maskedTextPanel').classList.remove('hidden');
    qs('maskedText').select();
    document.execCommand('copy');
    alert('変換文をクリップボードへコピーしました。');
  }
});

// 直前の手動マスク1回だけを取り消します。
qs('undoManualBtn').addEventListener('click', async () => {
  if (!currentSessionId) return alert('先にマスキングを実行してください。');
  try {
    const data = await postJson('/api/undo-manual', { session_id: currentSessionId });
    applyMaskResult(data);
  } catch (e) { alert(e.message); }
});

// プレビュー上で選択された文字列を、手動マスク対象として入力欄に入れます。
qs('review').addEventListener('mouseup', () => {
  const sel = window.getSelection();
  const text = sel ? sel.toString().trim() : '';
  if (text) qs('selectedText').value = text;
});

// 赤候補はダブルクリックで、区分選択なしにその他マスクとして確定します。
qs('review').addEventListener('dblclick', async (ev) => {
  const el = ev.target.closest('.candidate');
  if (!el) return;
  qs('selectedText').value = el.dataset.text || el.textContent;
  if (confirm(`「${qs('selectedText').value}」をマスクしますか？`)) {
    qs('manualMaskBtn').click();
  }
});

qs('manualMaskBtn').addEventListener('click', async () => {
  if (!currentSessionId) return alert('先にマスキングを実行してください。');
  const selectedText = qs('selectedText').value.trim();
  if (!selectedText) return alert('マスクする文字列を選択または入力してください。');
  try {
    const data = await postJson('/api/manual-mask', {
      session_id: currentSessionId,
      selected_text: selectedText,
    });
    if (!data.ok) alert('対象文字列が見つかりませんでした。');
    applyMaskResult(data);
    qs('selectedText').value = '';
  } catch (e) { alert(e.message); }
});

qs('buildPromptBtn').addEventListener('click', async () => {
  if (!currentSessionId) return alert('先にマスキングを実行してください。');
  try {
    const data = await postJson('/api/build-prompt', {
      session_id: currentSessionId,
      instruction: qs('instruction').value,
    });
    qs('promptText').value = data.prompt;
  } catch (e) { alert(e.message); }
});

qs('mockLlmBtn').addEventListener('click', async () => {
  if (!currentSessionId) return alert('先にマスキングを実行してください。');
  try {
    const data = await postJson('/api/mock-llm', {
      session_id: currentSessionId,
      prompt: qs('promptText').value,
    });
    qs('llmOutput').value = data.llm_output_masked;
  } catch (e) { alert(e.message); }
});

qs('remapBtn').addEventListener('click', async () => {
  if (!currentSessionId) return alert('先にマスキングを実行してください。');
  try {
    const data = await postJson('/api/remap', {
      session_id: currentSessionId,
      llm_output: qs('llmOutput').value,
    });
    qs('remappedOutput').value = data.remapped_output;
    qs('remapReport').textContent = JSON.stringify(data.report, null, 2);
  } catch (e) { alert(e.message); }
});
