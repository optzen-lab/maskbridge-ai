# MaskBridge MVP v9

MaskBridge is a local-first masking tool for safely preparing sensitive business text before using cloud-based LLM services.

It detects and masks high-confidence sensitive information, shows uncertain candidates for human review, and generates a masked text that can be copied and used outside the tool.

The current sample can run on Google Cloud Run, but real business use is assumed to be on-premise or in a controlled internal environment.

## Concept

Cloud-based LLMs are useful for summarizing, rewriting, organizing, and drafting business text.
However, business text may contain personal information, client information, investigation details, addresses, phone numbers, email addresses, and other sensitive content.

MaskBridge is designed to reduce that risk by masking sensitive or potentially sensitive parts before the text is sent to an external LLM.

The tool does not aim to fully automate judgment.
Instead, it combines rule-based force masking with human review.

* Clear and high-confidence patterns are force-masked.
* Uncertain terms are shown as red candidates.
* General nouns and common operation terms are excluded by whitelist.
* Users can manually mask any selected range.
* The final decision remains human-driven.

## LLM-facing mask IDs

LLM-facing mask IDs are coarse and neutral.

* `MASK_PLACE_0001` for place/address-related force masks
* `MASK_NAME_0001` for honorific person names and high-confidence name masks
* `MASK_IDENT_0001` for identifiers, contact information, numbers, dates, and alphanumeric runs
* `MASK_OTHER_0001` for manual masks and user-confirmed masks

Detailed labels such as school, company, hospital, facility, or family member are intentionally not used in LLM-facing text.
This keeps the masked text neutral and avoids giving unnecessary semantic hints to the downstream LLM.

## Current features

* Address/place force masking

  * prefecture/city/ward/town/village patterns
  * nearby numeric address tails
  * prefecture detection limited to the 47 Japanese prefecture names
* Honorific person force masking

  * examples: `山田さん`, `鈴木様`, `佐藤氏`, `田中先生`
* Report-style label-value masking

  * configurable in `config/profile_labels.yaml`
  * labels are kept and only values are masked
  * examples: name, address, phone number, email, family structure, relationship labels
* Phone/email/URL/IP/ZIP/case-number force masking
* Date force masking

  * examples: `2026年4月15日`, `4月15日`, `2026/04/15`, `8/14`
* Speech-transcript-friendly identifier masking

  * digit runs such as `090 の 1234 の 5678`
  * spoken number sequences such as `ゼロキューゼロ`
  * spoken email markers such as `アットマーク`, `アット`, `ドット`
  * alphabet/alphanumeric runs
* Particle and boundary based red candidate extraction

  * extracts likely noun candidates from Japanese sentence structure
  * excludes predefined general nouns and UI/demo terms
* Compound boundary handling

  * avoids false candidates from expressions such as `場合は`, `場合に`, `ときは`, `際は`, `以外は`
  * predicate-like expressions before `場合は` / `場合に` are excluded where appropriate
  * nominal expressions such as `山田の場合は` are kept as candidates when necessary
* Pronoun and demonstrative exclusion
* General noun whitelist in `config/general_nouns_whitelist.yaml`
* Optional dictionary force masking, disabled by default
* Manual range masking by text selection
* One-step undo for the latest manual operation
* Copy masked text to clipboard
* Prompt generation, mock LLM, remapping, and audit/mapping file output
* Storage policy control in `config/storage_policy.yaml`

## Review candidate policy

MaskBridge uses red candidates as review hints.

A red candidate does not mean that the term must always be masked.
It only means that the term may require human review.

To avoid excessive false positives, common general nouns and operation-related terms are excluded by whitelist.
This makes the screen easier to review and allows unclear items to remain visible as candidates.

The whitelist can be adjusted for each business domain.

## Report-style label-value masking

MaskBridge supports report-style text such as:

* `氏名：山田太郎`
* `住所：岡山県...`
* `電話番号 090...`
* `家族構成：...`
* `父 太郎`
* `長男 豊`

Labels are detected based on `config/profile_labels.yaml`.

The label itself is kept, and only the value side is masked.
This preserves the structure of the report while preventing sensitive values from being exposed.

## Configuration files

Main configuration files:

* `config/profile_labels.yaml`

  * report-style label-value detection labels
* `config/masking_rules.yaml`

  * masking behavior and standalone name candidate settings
* `config/general_nouns_whitelist.yaml`

  * common words and UI/demo terms excluded from red candidates
* `config/storage_policy.yaml`

  * controls whether original input, masked text, mapping files, audit logs, and remapped output are saved
* `config/sample_dictionary.yaml`

  * optional dictionary masking sample

## Local startup

```bash
pip install -r requirements.txt
python app.py
```

Open:

```text
http://127.0.0.1:8080
```

## Docker startup

```bash
docker build -t maskbridge .
docker run --rm -p 8080:8080 maskbridge
```

## Google Cloud Run deployment

Cloud Run deployment is intended for demos only.

Example:

```bash
gcloud run deploy maskbridge \
  --source . \
  --region asia-northeast1 \
  --allow-unauthenticated
```

Recommended demo settings:

```text
Minimum instances: 0
Maximum instances: 1
Memory: 512MiB
CPU: 1
```

Do not enter real client data, personal information, medical information, investigation details, or confidential business information in a public cloud demo.

## Important operation notes

* Cloud deployment is for demos only.
* Production use is assumed to be on-premise or in a controlled internal environment.
* `mapping.json` is sensitive because it contains the correspondence between mask IDs and original text.
* By default, original input and remapped output should not be saved unless a retention policy has been decided.
* `data/sessions/` contains temporary working data during use.
* In Cloud Run, local files are temporary and are lost when the instance is stopped.
* Real operation should define whether session data is stored, deleted, or kept only in memory.

## Public sample warning

The public sample is only for testing the tool behavior.

Do not enter:

* real personal information
* client information
* contract information
* investigation records
* medical or health information
* confidential internal documents

## Development notes

MaskBridge currently avoids dependence on external AI APIs and heavy NLP models.

It mainly uses:

* regular expressions
* configurable term lists
* sentence boundary and particle-based heuristics
* whitelist-based candidate exclusion
* Flask-based web UI

Additional Python libraries or NLP components can be integrated later to improve detection accuracy, depending on the target business domain and deployment environment.

## Repository hygiene

Before publishing to GitHub, remove generated cache and temporary files:

```powershell
Get-ChildItem -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force
Get-ChildItem -Recurse -Filter "*.pyc" | Remove-Item -Force
```

Keep only `.gitkeep` under `data/sessions/`.

```text
data/sessions/.gitkeep
```

Do not commit actual session files, real mapping files, client data, or customer-specific dictionaries.
