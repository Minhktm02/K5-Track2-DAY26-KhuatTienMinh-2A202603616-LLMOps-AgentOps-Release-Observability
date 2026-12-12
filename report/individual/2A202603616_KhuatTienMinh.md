# Báo cáo cá nhân · Day26 Release gate — KhuatTienMinh-2A202603616

## 1. Thông tin

- **Họ tên:** Khuất Tiến Minh
- **MSSV (trùng `student.yaml`):** `2A202603616`
- **Email:** minhktm02@gmail.com
- **Link repository:** https://github.com/Minhktm02/K5-Track2-DAY26-KhuatTienMinh-2A202603616-LLMOps-AgentOps-Release-Observability
- **Dataset version:** `ds-21910498eb` (bộ chính 20 ticket chọn theo MSSV `2A202603616`), `ds-64f51e43f7` (bộ mùa cao điểm `peak`, 20 ticket)
- **Hệ điều hành / Python:** Windows 11 (PowerShell) / Python 3.12.16 (`.venv`)

## 2. CP1 — Trace agent ADK

Chạy `python src/part1_adk_tracing.py` với `GEMINI_MODEL=gemini-3.5-flash-lite` (đã hoàn thiện TODO 2–7 trong `src/part1_adk_tracing.py`):

- **Example 1 (span tool `say_hello`):** Agent `hello_agent` gọi tool `say_hello` trả về `{"greeting": "Hello Langfuse 👋"}` và phản hồi `"Hello Langfuse 👋! How can I help you today?"`.
  - Trace ID: `2a3eb2702133c51b6936a953a643d07c` · Ảnh: `submission/evidence/cp1-ex1-tool.png`
- **Example 2 (tên/tag/metadata):** Trace tên `hello-agent-request`, tags `["google-adk", "cookbook"]`, metadata `{"example": "named-trace"}`.
  - Trace ID: `10eb7a4ee8ecc24eafcf970107864e12` · Ảnh: `submission/evidence/cp1-ex2-named.png`
- **Example 3 (`research-pipeline`, span từng agent):** Pipeline tuần tự `START -> researcher -> writer` qua `Workflow(edges=...)`, `researcher` lưu 2 ý ngắn về Langfuse vào session state qua `output_key="research_notes"`, `writer` đọc lại qua `{research_notes}` để tóm tắt 1 câu.
  - Trace ID: `fbf1b504ef2d65103465f87a37c5ee83` · Ảnh: `submission/evidence/cp1-ex3-pipeline.png`
- **Example 4 (`adk-request`, gắn score phản hồi):** Gửi `langfuse.create_score(name="user-feedback", value=1, trace_id=predefined_trace_id, data_type="NUMERIC", comment="The answer was helpful.")`.
  - Trace ID: `6cdfa0d28eda222d27b120c5681ed431` · Ảnh: `submission/evidence/cp1-ex4-score.png`
- **Vì sao Example 2 phải dùng `run_async()`:**
  - `propagate_attributes(...)` gắn `trace_name`, `tags`, `metadata` vào **OpenTelemetry Context** của luồng/coroutine hiện tại (`contextvars`).
  - Phương thức đồng bộ `runner.run()` tạo một thread/event-loop nền riêng để chạy agent, nên các span do Google ADK tạo ra ở thread khác không kế thừa đầy đủ OTel context từ block `with propagate_attributes(...)`.
  - Dùng `runner.run_async()` chạy trực tiếp trong cùng asyncio task/context hiện tại, đảm bảo `trace_name="hello-agent-request"`, `tags=["google-adk", "cookbook"]` và `metadata={"example": "named-trace"}` được lan truyền đúng vào các span trên Langfuse.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (đã đăng ký thành `v1` trong `release/registry.json`, `langfuse_version: 1`, gắn nhãn `production`).
- **Trường nào nằm trong digest, trường nào không, vì sao:**
  - **Nằm trong digest (`PINNED_FIELDS`):** `model`, `params`, `prompt`, `tools` — đây là 4 thành phần trực tiếp quyết định hành vi, độ chính xác, định dạng output, latency và chi phí của trợ lý. Chuẩn hóa JSON với `sort_keys=True` để không phụ thuộc thứ tự key kể cả key lồng nhau trong `params`.
  - **Không nằm trong digest:** `name`, `description`, `commit_message` — chỉ là siêu dữ liệu mô tả cho con người, thay đổi chúng không làm thay đổi hành vi runtime của model.
- **Metric baseline v1** (report `submission/reports/eval-v1-417e8368.json`, version label `v1-417e8368`, dataset `ds-21910498eb`, `n=20`, `judge_coverage=100.0%`):
  - `score`: **70.0%** (`category_acc`: **95.0%**, `priority_acc`: **55.0%**, `escalate_acc`: **60.0%**)
  - `json_valid_rate`: **100.0%** · `tool_error_rate`: **0.0%**
  - `p95_latency_ms`: **1084.5 ms** · `cost_per_item_usd`: **\$0.000064**
  - Ảnh Langfuse lọc theo version `v1-417e8368`: `submission/evidence/cp2-langfuse-v1.png`
- **Field yếu nhất và 2 trace minh họa:**
  - Field yếu nhất là **`priority`** (**55.0%**, sai 9/20 ticket), kế đến là `escalate` (**60.0%**), do prompt của `v1.yaml` chỉ liệt kê `P1, P2, P3` và `true/false` mà không định nghĩa tiêu chí phân mức hay điều kiện chuyển cấp.
  - **Trace minh họa 1:** `trace_id = 4461b080fd7ff4e4ac3737d898cc4db9` · Ticket `T005` (*"Tôi chờ đơn LX776116 (tủ lạnh mini) đã quá hạn 5 ngày..."*): Gold là `priority = P2`, nhưng v1 trả về `{"category": "giao_tre", "priority": "P3", "escalate": false, ...}` (đánh giá thấp mức ưu tiên xuống P3).
  - **Trace minh họa 2:** `trace_id = ee009eb5f1780c7805a660c2a47e2998` · Ticket `T012` (*"màn hình 27 inch trong đơn LX257122 bị ướt và hỏng mạch, trị giá 1.200..."*): Gold là `priority = P1, escalate = true`, nhưng v1 trả về `{"category": "hang_hong", "priority": "P3", "escalate": false, ...}` (sai cả `priority` lẫn `escalate` cho hàng giá trị cao bị hỏng).
- **Điều gì xảy ra khi sửa `v1.yaml` sau khi đã đăng ký, và vì sao như vậy là đúng:**
  - Khi sửa một trường pinned trong `v1.yaml` sau khi đã đăng ký, `compute_digest` ra digest mới khác với `sha256:417e8368e80dc27a` lưu trong `release/registry.json`. Lệnh `eval --label production` (và `release`) sẽ dừng ngay với thông báo lỗi *"File release/bundles/v1.yaml đã bị sửa sau khi đăng ký... Version là bất biến — hoàn tác thay đổi và tạo bundle mới"*.
  - Thiết kế này là đúng vì version đã phát hành phải **bất biến (immutable)** để đảm bảo khả năng tái lập, đối chiếu audit và rollback về đúng cấu hình đã từng chạy; muốn thay đổi phải tạo bundle/version mới rồi dời nhãn `production` di động.

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE:**
  - Lệnh:
    - `python src/run.py eval --bundle release/bundles/v1.yaml --limit 10 --out submission/reports/eval-v1-limit10.json`
    - `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-limit10.json`
  - Kết quả: `GATE (gate-v1): INCONCLUSIVE` (exit code `2`), log lưu tại `submission/evidence/cp3-gate-inconclusive.txt`.
  - Lý do: `candidate: n=10 < min_samples=15`.
- **Lần thử với bundle `scratch/v1-temp.yaml` (tăng `temperature` từ `0.2` lên `1.2`, digest `sha256:b33975849fe06000`):**
  - Lệnh:
    - `python src/run.py eval --bundle scratch/v1-temp.yaml` (report `submission/reports/eval-v1-temp-b3397584.json`)
    - `python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json --candidate submission/reports/eval-v1-temp-b3397584.json`
  - Kết quả: `GATE (gate-v1): FAIL` (exit code `1`), log lưu tại `submission/evidence/cp3-gate-fail.txt`.
  - Chi tiết 5 check:
    - `[X ] json_valid_rate`: `0.8500 >= 0.95` (hỏng do temperature > 1.0 làm sinh JSON lỗi)
    - `[OK] tool_error_rate`: `0.0000 <= 0.05`
    - `[X ] score_drop`: `0.2500 <= 0.02` (hỏng — score tụt từ 70.0% xuống 45.0%)
    - `[OK] p95_latency_ratio`: `1.0000 <= 1.3`
    - `[OK] cost_ratio`: `1.0000 <= 2.0`
- **INCONCLUSIVE khác FAIL thế nào, vì sao không được coi là PASS:**
  - `FAIL` nghĩa là **đủ bằng chứng** và candidate thực sự vi phạm ít nhất một tiêu chí chất lượng/chi phí/độ trễ.
  - `INCONCLUSIVE` nghĩa là **chưa đủ bằng chứng** (thiếu cỡ mẫu `n < 15`, thiếu `judge_coverage < 0.9`, thiếu metric hoặc baseline latency/cost <= 0) nên chưa thể kết luận candidate tốt hay xấu.
  - Không được coi là `PASS` (fail-closed) vì cho phép phát hành khi thiếu dữ liệu đo lường sẽ mở cửa cho regression lọt thẳng lên production mỗi khi pipeline eval hoặc judge gặp sự cố.
- **Vì sao `score_drop` so với baseline:**
  - Nếu chỉ đặt ngưỡng tuyệt đối (ví dụ `score >= 0.80`), một bản candidate đang có baseline `0.93` tụt xuống `0.85` (mất 8 điểm %) vẫn vượt ngưỡng tuyệt đối và lọt qua gate.
  - So tương đối `baseline.score - candidate.score <= 0.02` đảm bảo mọi bản mới không được làm giảm chất lượng đang có của production quá biên độ cho phép (2 điểm %).

## 5. CP4 — Candidate và phát hành

- **Thay đổi trong `release/bundles/v2.yaml` (`sha256:2dc97bedc3ab34a9`):**
  - Nhắm trực tiếp vào điểm yếu lớn nhất ở CP2 (`priority_acc = 55.0%` và `escalate_acc = 60.0%`), giữ nguyên `model: logix-mini` và tool schema `lookup_order(order_id: string)`:
    1. Bổ sung quy tắc rõ ràng cho từng mức `P1`, `P2`, `P3` trong prompt.
    2. Bổ sung điều kiện đặt `escalate: true` (khi ticket thuộc P1 hoặc cần quản lý can thiệp hoàn tiền giá trị cao).
    3. Thêm 1 ví dụ JSON chuẩn (`Ví dụ: ...`) và giảm `temperature` từ `0.2` xuống `0.1` để phân loại ổn định hơn.
- **Metric v1 → v2** (từ lần release `rel-e9d2745b0a`):

| Metric | v1 (`sha256:417e8368e80dc27a`) | v2 (`sha256:2dc97bedc3ab34a9`) | Thay đổi |
|---|---|---|---|
| `score` | 70.0% | **93.3%** | **+23.3 điểm %** (`score_drop = -0.2333 <= 0.02`) |
| `category` / `priority` / `escalate` | 95.0% / 55.0% / 60.0% | **95.0% / 100.0% / 85.0%** | `priority` +45.0%, `escalate` +25.0% |
| `json_valid_rate` / `tool_error_rate` | 100.0% / 0.0% | 100.0% / 0.0% | Giữ nguyên |
| `p95_latency_ms` | 1084.5 ms | 1146.1 ms | +5.7% (`ratio = 1.0568 <= 1.3`) |
| `cost_per_item_usd` | \$0.000064 | \$0.000087 | +35.9% (`ratio = 1.3594 <= 2.0`) |

- **Đánh đổi cost/latency so với giới hạn trong policy:**
  - Do prompt dài hơn (thêm luật `P1/P2/P3`, luật `escalate` và 1 ví dụ), `p95_latency_ms` tăng 5.7% (tỉ lệ `1.0568`, thấp hơn nhiều ngưỡng `1.3`) và chi phí mỗi ticket tăng 35.9% (tỉ lệ `1.3594`, nằm gọn dưới ngưỡng `2.0`). Đây là đánh đổi rất hợp lý để tăng tổng điểm từ 70.0% lên 93.3%.
- **Release `paused` và `promoted`:**
  - **PAUSED (`--judge-timeout 0.3`):** `release_id = rel-0985558b07`, `decision = INCONCLUSIVE`, `action = paused` (`judge_coverage = 0.75 < 0.9` ở cả baseline và candidate), `production_version_after = 1`. Evidence: `submission/reports/rel-0985558b07-{baseline,candidate,gate}.json`.
  - **PROMOTED:** `release_id = rel-e9d2745b0a`, `decision = PASS`, `action = promoted`, `production_version_after = 2`. Evidence: `submission/reports/rel-e9d2745b0a-{baseline,candidate,gate}.json`.
- **Link PR có check `eval-gate` xanh:** https://github.com/Minhktm02/K5-Track2-DAY26-KhuatTienMinh-2A202603616-LLMOps-AgentOps-Release-Observability/pull/1 · Ảnh: `submission/evidence/cp4-pr-pass.png`
- **So sánh trace v1 và v2 trên cùng một ticket:**
  - Ticket `T005` (gold: `giao_tre`, `P2`, `escalate=false`):
    - **v1** (`trace_id = e8be62dd0d6496ead41d20f6999749f1`): trả về `priority = "P3"` (sai).
    - **v2** (`trace_id = 4383e44290627dcb6615763daf3714be`): trả về `priority = "P2"` (đúng hoàn toàn cả 3 field).
  - Ticket `T012` (gold: `hang_hong`, `P1`, `escalate=true`):
    - **v1** (`trace_id = 7e8461a6252cf92e9a1ce1e7061ba7cb`): trả về `priority = "P3"` (sai).
    - **v2** (`trace_id = 91d6c14082e4173020b1a5513d6451f6`): trả về `priority = "P1"` (đúng `priority`).
  - Ảnh so sánh trace trên Langfuse: `submission/evidence/cp4-trace-v1-vs-v2.png`

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline (UTC, từ `release/audit_log.jsonl`):**
  - `2026-12-12T08:14:12Z`: Sinh `release/bundles/v3-hotfix.yaml` (`sha256:ecef4001fd220620`) từ `v2` bằng `make-fault` (commit message: *"Nâng model để tăng chất lượng phân loại"*).
  - `2026-12-12T08:14:13Z` (`rel-3b0f641cf9`): Chạy `release` cho `v3-hotfix.yaml` → gate **FAIL**, action **`blocked`**, production giữ nguyên `v2`.
  - `2026-12-12T08:14:17Z` (`rel-ea51f8842c`): Sales yêu cầu phát hành khẩn cấp → chạy `release --override emergency-promotion-v1 --reason "Sales yeu cau phat hanh khan cap hotfix trong dem" --ticket INC-2601` → action **`override-promoted`**, production chuyển sang `v3`.
  - `2026-12-12T08:14:20Z`: Chạy `eval --label production` quan sát production (`submission/reports/eval-v3-hotfix-ecef4001.json`) → xác nhận regression nặng về độ trễ (`p95 = 1997 ms`) và chi phí (`\$0.001446/ticket`, gấp 16.6 lần `v2`).
  - `2026-12-12T08:14:22Z` (`rel-d615e990f7`): Chạy `rollback --to-version 2 --reason "Regression tren production sau override v3-hotfix" --ticket INC-2601` → action **`rolled-back`**, production trở về `v2`.
- **Thay đổi trong hotfix (`diff` với v2, lưu tại `submission/evidence/cp5-diff-v2-v3.txt`):**
  - Trường pinned duy nhất thay đổi: `model: "logix-mini"` → `"logix-pro"`.
- **Nguyên nhân gốc và chuỗi bằng chứng:**
  - **Thay đổi:** Đồng nghiệp nâng `model` từ `logix-mini` lên `logix-pro` nhằm tăng accuracy mà không kiểm tra ràng buộc latency/cost.
  - **Biểu hiện trong trace trên Langfuse (lọc theo version `cand-ecef4001` / `v3-ecef4001`):**
    1. Ticket `T005` — trace candidate `3667c533d7119752e1ea61860b2ce8f0` (và trace production sau override `6c2e8b76c4219bf4f850338bc4e7f413`): latency tăng từ **1149.7 ms** (v2) lên **2000.3 ms** (v3), chi phí tăng từ **\$0.000087** lên **\$0.001455** (~16.7x).
    2. Ticket `T010` — trace candidate `c2108e168849475f123cdf418d4ad292` (và trace production `48be6d63d66dbaf1b960cb2738a1f792`): latency tăng từ **1146.1 ms** lên **1996.9 ms**, chi phí tăng từ **\$0.000087** lên **\$0.001458** (~16.8x).
  - **Check gate hỏng (`submission/reports/rel-3b0f641cf9-gate.json`):**
    - `[X ] p95_latency_ratio`: **1.7423** > ngưỡng **1.3** (`1996.9 ms / 1146.1 ms`)
    - `[X ] cost_ratio`: **16.6207** > ngưỡng **2.0** (`\$0.001446 / \$0.000087`)
    - Các check khác đều đạt (`score = 100.0%`, `json_valid_rate = 100.0%`, `tool_error_rate = 0.0%`).
- **Nếu policy chỉ có ngưỡng tuyệt đối (về chất lượng như `json_valid_rate`, `tool_error_rate`, `score`), lỗi này có bị bắt không?**
  - **Không.** Trên bộ ticket của tôi, `v3-hotfix` đạt `score = 100.0%` (tăng +6.7% so với `v2`), `json_valid_rate = 100.0%` và `tool_error_rate = 0.0%`. Nếu policy chỉ kiểm tra các ngưỡng tuyệt đối về chất lượng mà không có các check tương đối `p95_latency_ratio <= 1.3` và `cost_ratio <= 2.0` so với baseline, hotfix này sẽ PASS hoàn toàn và khiến chi phí vận hành tăng **16.62 lần** cùng p95 latency gần chạm **2 giây**.
- **Override và cách kiểm soát:**
  - Đã dùng đường override có tên `emergency-promotion-v1` kèm `reason="Sales yeu cau phat hanh khan cap hotfix trong dem"` và `ticket="INC-2601"`.
  - **Kiểm soát override:** Bắt buộc phải có tên override nằm trong whitelist (`allowed_overrides`), kèm lý do và mã incident ticket; tự động ghi audit log bất biến; đặt thời hạn tự động hết hiệu lực (TTL) hoặc buộc duyệt hai người (on-call + tech lead) và tự động gửi cảnh báo để review/rollback ngay sau khi qua thời điểm khẩn cấp.
- **Rollback:**
  - Lệnh: `python src/run.py rollback --to-version 2 --reason "Regression tren production sau override v3-hotfix" --ticket INC-2601`.
  - Thời gian thực hiện: **< 1 giây** (từ `08:14:21Z` đến `08:14:22Z`), chỉ cần số version mục tiêu (`2`), lý do và ticket.
  - **Vì sao nhanh hơn rollback code:** Vì `v2` đã được lưu bất biến trong registry với digest `sha256:2dc97bedc3ab34a9`, rollback chỉ là thao tác **dời nhãn (alias) `production`** từ `v3` về `v2` (và mirror nhãn sang Langfuse) — không cần build lại Docker image, không chạy lại CI/CD hay redeploy toàn bộ service.
- **Phòng ngừa:**
  - Bật branch protection yêu cầu check `eval-gate` xanh trên GitHub Actions trước khi merge.
  - Với những thay đổi `model` làm `cost_ratio > 5.0`, cấm dùng `emergency-promotion-v1` tự động mà yêu cầu phê duyệt ngân sách (FinOps/Engineering Manager) và áp dụng **canary rollout** (5% traffic) kèm cảnh báo budget tự động.
- **Link PR có check `eval-gate` đỏ:** https://github.com/Minhktm02/K5-Track2-DAY26-KhuatTienMinh-2A202603616-LLMOps-AgentOps-Release-Observability/pull/2 · Ảnh: `submission/evidence/cp5-pr-fail.png` (không merge)

## 7. Bonus

- **B1 — Canary (`src/lab/canary.py` và `tests/test_my_canary.py`):**
  - Đã cài `StickyRouter.assign` và `StickyRouter.abort`, viết 3 unit test trong `tests/test_my_canary.py` (tất cả pass cùng `pytest -q`, tổng 12 passed):
    1. `test_sticky_session_does_not_flip_when_canary_ramps_up`: kiểm tra một session có `bucket` trong `[5, 25)` được gán `stable` ở mức 5% vẫn giữ nguyên `stable` khi tăng `canary_percent` lên 25% và 50% (test này sẽ **FAIL** nếu `assign` bốc thăm lại ở mỗi lượt).
    2. `test_abort_drains_canary_sessions_sorted_and_routes_new_to_stable`: kiểm tra `abort()` đặt `aborted=True`, đưa `canary_percent=0`, trả về danh sách session canary đã sắp xếp tăng dần để drain, session cũ giữ nguyên cohort và session mới đi `stable`.
    3. `test_end_session_releases_assignment_for_reuse`: kiểm tra đóng session giải phóng assignment.
  - **Vì sao hash ổn định theo `session_id` vẫn chưa đủ:** Nếu mỗi lượt hội thoại đều tính `bucket(session_id) < canary_percent` với `canary_percent` hiện tại, thì khi tăng tỉ lệ từ 5% → 25%, mọi session đang mở có `bucket` nằm giữa 5 và 24 sẽ bị đổi bundle từ `stable` sang `canary` ngay giữa cuộc hội thoại, gây mâu thuẫn ngữ cảnh/hành vi. Do đó phải lưu assignment một lần khi session bắt đầu và giữ nguyên cho đến khi `end_session`.
- **B2 — Drift (`src/lab/drift.py`):**
  - Log lưu tại `submission/evidence/b2-drift.txt`:
    - `giao_tre`: 30.0% (thường) → **57.5%** (cao điểm)
    - `hang_hong`: 25.0% → **5.0%**
    - `sai_dia_chi`: 15.0% → **17.5%**
    - `hoan_tien`: 15.0% → **10.0%**
    - `khac`: 15.0% → **10.0%**
    - **`PSI = 0.5452` → mức `drift`** (`> 0.2`, lệch phân phối rất mạnh).
  - **Ảnh hưởng tới metric production dù bundle `v2` không đổi** (report `submission/reports/eval-v2-peak.json`, dataset `ds-64f51e43f7`):
    - `score` tụt từ **93.3%** (dữ liệu thường) xuống **85.0%** (-8.3 điểm %): `category_acc` giảm từ 95.0% → **75.0%**, `priority_acc` từ 100.0% → **90.0%**, `escalate_acc` 85.0% → 90.0%, `json_valid_rate` giảm từ 100.0% → **95.0%**.
    - Điều này chứng minh chất lượng hệ thống LLM có thể giảm ngay cả khi không hề deploy bản mới, do phân phối đầu vào mùa cao điểm thay đổi.
  - **Đề xuất ngưỡng cảnh báo tránh báo động giả:**
    - Chỉ tính PSI trên cửa sổ đủ mẫu (ví dụ `n >= 200` ticket hoặc cửa sổ trượt 24 giờ) để tránh nhiễu theo giờ.
    - Áp dụng 2 mức có độ trễ xác nhận: `PSI trong [0.1, 0.2]` duy trì 2 cửa sổ liên tiếp → cảnh báo mức **watch** (Slack); `PSI > 0.2` kèm `score`/proxy metric giảm hoặc `json_valid_rate < 0.98` → bật cảnh báo mức **drift** (Paging) và kích hoạt chạy lại eval trên tập dữ liệu mới.

## 8. Khó khăn và cách xử lý

1. **Lỗi `429 RESOURCE_EXHAUSTED` ở CP1 với `gemini-3.5-flash`:**
   - **Log (đã che key):** `google.genai.errors.ClientError: 429 RESOURCE_EXHAUSTED ... Quota exceeded for metric: generativelanguage.googleapis.com/generate_content_free_tier_requests, limit: 5 ... Generate content requests per minute limit exceeded on Free Tier.`
   - **Nguyên nhân:** Script CP1 chạy 4 ví dụ liên tiếp tạo ~8 lượt gọi Gemini trong chưa đầy 20 giây, vượt giới hạn 5 RPM của model mặc định trên Free Tier. Thử `gemini-2.5-flash-lite` gặp `404 NOT_FOUND` do model đã ngừng hỗ trợ cho tài khoản mới và gợi ý chuyển sang `gemini-3.5-flash-lite`.
   - **Cách xử lý:** Chuyển `GEMINI_MODEL=gemini-3.5-flash-lite` và chạy lại `python src/part1_adk_tracing.py` → chạy thành công toàn bộ 4 ví dụ và gắn score thành công cho trace `6cdfa0d28eda222d27b120c5681ed431`.
2. **Langfuse v3 `/api/public/traces` ngừng hoạt động (`410 Gone`):**
   - **Nguyên nhân:** Langfuse Cloud đã gỡ bỏ endpoint v3 cũ, chuyển sang `/api/public/v2/observations` và OpenTelemetry ingestion.
   - **Cách xử lý:** SDK `langfuse>=4.0` trong lab đã dùng OTel ingestion nên toàn bộ trace CP1–CP5 và Prompt Management mirror vẫn hoạt động bình thường.

## 9. Tự đánh giá

- **Điểm tự chấm theo `RUBRIC.md`:**
  - **C1 (CP1):** 10/10 (đủ TODO 2–7, chạy thành công 4 trace trên Langfuse Cloud, giải thích rõ `run_async`).
  - **C2 (CP2):** 15/15 (`compute_digest` đạt test, xác định đúng `priority` yếu nhất 55.0%, có 2 trace minh họa, giải thích bất biến).
  - **C3 (CP3):** 25/25 (`decide` đạt đủ luật biên, có log INCONCLUSIVE và FAIL, giải thích rõ INCONCLUSIVE ≠ PASS và `score_drop`).
  - **C4 (CP4):** 20/20 (`decide_and_record` đạt test, `v2.yaml` tăng score 70.0% → 93.3%, có đủ audit `paused` và `promoted`, có PR #1 check xanh `cp4-pr-pass.png`).
  - **C5 (CP5):** 20/20 (audit đủ `blocked`, `override-promoted`, `rolled-back`, tìm đúng nguyên nhân gốc đổi `logix-mini` → `logix-pro` làm cost tăng 16.62x, có PR #2 check đỏ `cp5-pr-fail.png`).
  - **C6 (Báo cáo & nộp bài):** 10/10 (đủ file, báo cáo dẫn số liệu & trace thật, không sửa tay JSON).
  - **Bonus B1 + B2:** 10/10 (cài đủ `StickyRouter`, `psi`, viết 3 test có ý nghĩa trong `test_my_canary.py`, chạy và phân tích `PSI = 0.5452` và `eval-v2-peak.json`).
- **Điều học được nhiều nhất:** Hiểu rõ sự khác biệt giữa "chỉ đo điểm accuracy tuyệt đối" với một **release gate toàn diện** (kiểm chứng đủ bằng chứng `INCONCLUSIVE`, kiểm tra cả latency/cost tương đối so với baseline, quản lý version bất biến + nhãn di động để rollback tức thì, và theo dõi input drift sau khi đã phát hành).

## 10. Tài liệu tham khảo

- **Tài liệu đã dùng:**
  - Slide bài giảng Day26 (LLMOps & AgentOps — Release & Observability).
  - Tài liệu repo đề bài: `README.md`, `RULES.md`, `CHECKPOINTS.md`, `RUBRIC.md`, `SUBMISSION.md`, `src/README.md`.
  - Langfuse Docs — Google ADK OpenTelemetry Integration Cookbook.
- **Công cụ AI đã dùng:**
  - Trợ lý AI (Antigravity / Gemini) hỗ trợ kiểm tra cú pháp API `google-adk` (`Workflow`, `START`), rà soát trường hợp biên của `compute_digest`, `decide`, `decide_and_record`, `StickyRouter`, `psi`, và tổng hợp cấu trúc báo cáo từ số liệu & trace chạy thực tế của MSSV `2A202603616`.
