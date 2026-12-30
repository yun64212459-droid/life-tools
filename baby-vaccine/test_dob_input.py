#!/usr/bin/env python3
"""아기 예방접종 웹앱 — 생년월일 직접 입력 개선 검증.

실제 baby-vaccine/index.html 안의 스크립트를 quickjs(실제 JS 엔진)로 그대로 실행해
  (1) BABYVAX-LOGIC 블록의 순수 함수(포맷·커서·편집·검증)
  (2) 최소 DOM shim 위에서 돌리는 페이지 스크립트 전체(타이핑·붙여넣기·백스페이스·계산 버튼·달력·예시·초기화·저장값 복원)
  (3) 정적 규칙(직접 입력 입력칸, 면책 문구 2곳, 개인정보 0건, 외부 전송 없음)
을 검사한다.

실행: python3 work/life-tools/baby-vaccine/test_dob_input.py
"""
import json
import re
import sys
from pathlib import Path

try:
    import quickjs
except ImportError:
    print("quickjs 없음 — pip install quickjs 필요")
    sys.exit(2)

HTML_PATH = Path(__file__).resolve().parent / "index.html"
html = HTML_PATH.read_text(encoding="utf-8")

fails = []
checks = 0


def ok(label, cond, detail=""):
    global checks
    checks += 1
    if not cond:
        fails.append(label + (("  → " + detail) if detail else ""))
    print(("PASS  " if cond else "FAIL  ") + label + (("  → " + detail) if detail and not cond else ""))


# ───────────────────────── 0. 정적 규칙 ─────────────────────────
ok("script 태그 1개 · 외부 스크립트 없음", len(re.findall(r"<script\b", html)) == 1 and "<script src" not in html)
inp = re.search(r'<input id="dob"[^>]*>', html, re.S)
ok("#dob 입력칸 존재", bool(inp))
if inp:
    tag = inp.group(0)
    ok('#dob는 type="text" 직접 입력칸', 'type="text"' in tag)
    ok('#dob inputmode="numeric"', 'inputmode="numeric"' in tag)
    ok("#dob maxlength=10", 'maxlength="10"' in tag)
    ok("#dob placeholder는 일반 예시(20240515)", 'placeholder="예: 20240515"' in tag)
ok('보조 달력 입력칸(#dob-picker, type="date") 존재', 'id="dob-picker"' in html and 'class="dob-picker" type="date"' in html)
ok('"계산" 버튼 존재', 'id="calc-btn"' in html and ">계산</button>" in html)
ok("달력 아이콘 버튼 존재", 'id="cal-wrap"' in html and "📅" in html)
# .btn 규칙보다 앞에 쓰인 보조 버튼 규칙이 .btn에 덮이지 않도록 두 단계 선택자를 쓴다
ok("보조 버튼 규칙 특이도(.btn.btn-sm / .btn.dob-calc)", ".btn.btn-sm {" in html and ".btn.dob-calc {" in html)
# 달력 보조 입력칸은 감춰진 오버레이이지만 키보드로도 닿게 tabindex를 막지 않는다
ok("달력 보조 입력칸 tabindex=-1 아님", 'id="dob-picker"' in html and 'tabindex="-1"' not in re.search(r'<input id="dob-picker"[^>]*>', html, re.S).group(0))

# 개인정보 0건 — 실제 아이 생일·이름·전화번호·이메일이 코드/예시에 없어야 한다.
for forbidden in ["20250605", "2025-06-05", "2025.06.05", "2025/06/05", "윤여준", "여준", "6421-2459", "semi2929@"]:
    ok("개인정보/실제 생일 미포함: %s" % forbidden, forbidden not in html)

# 면책 문구 2곳 유지
ok("면책 1(하단 기준·전문의 확인) 유지",
   "실제 접종 간격과 여부는 아이 건강 상태에 따라 담당 소아청소년과 전문의와 반드시 확인하세요." in html)
ok("면책 2(이유식 참고용·전문의 상담) 유지",
   "질병관리청 2026 개정판·대한소아청소년과학회 기준 참고용입니다. 알레르기 의심 반응 시 즉시 중단하고 전문의와 상담하세요." in html)
ok("개인정보 안내(기기 브라우저에만 저장) 유지",
   "현재 기기 브라우저에만 저장" in html and "외부 서버로 전송되지 않습니다" in html)

# 외부 전송 없음
for bad in ["fetch(", "XMLHttpRequest", "sendBeacon", "navigator.", "gtag", "analytics", "googletagmanager"]:
    ok("외부 전송 코드 없음: %s" % bad, bad not in html)

# localStorage 호환 키
ok("localStorage 키 baby_dob 유지(ISO YYYY-MM-DD)", '"baby_dob"' in html and "baby_dob" in html)

# ───────────────────────── 1. 순수 로직 블록 ─────────────────────────
m = re.search(r"/\* ==== BABYVAX-LOGIC:START ==== \*/(.*?)/\* ==== BABYVAX-LOGIC:END ==== \*/", html, re.S)
ok("BABYVAX-LOGIC 블록 존재", bool(m))
if not m:
    sys.exit(1)

LOGIC_TESTS = r"""
var out = [];
function eq(label, got, want) { out.push({label: label, ok: got === want, got: JSON.stringify(got), want: JSON.stringify(want)}); }
function truthy(label, v) { out.push({label: label, ok: !!v, got: JSON.stringify(v), want: "truthy"}); }

// formatDigits
eq("fmt 1자리", BABYVAX.formatDigits("2"), "2");
eq("fmt 3자리", BABYVAX.formatDigits("202"), "202");
eq("fmt 4자리 → 하이픈 안내", BABYVAX.formatDigits("2024"), "2024-");
eq("fmt 5자리", BABYVAX.formatDigits("20240"), "2024-0");
eq("fmt 6자리 → 하이픈 안내", BABYVAX.formatDigits("202405"), "2024-05-");
eq("fmt 7자리", BABYVAX.formatDigits("2024051"), "2024-05-1");
eq("fmt 8자리", BABYVAX.formatDigits("20240515"), "2024-05-15");
eq("fmt 9자리 잘림", BABYVAX.formatDigits("20240515999"), "2024-05-15");
eq("fmt 구분자 섞인 입력", BABYVAX.formatDigits("2024.05.15"), "2024-05-15");
eq("fmt 공백 섞인 입력", BABYVAX.formatDigits(" 2024 / 05 / 15 "), "2024-05-15");

// caretAfterDigits
eq("caret 0", BABYVAX.caretAfterDigits("2024-05-15", 0), 0);
eq("caret 4자리(하이픈 뒤)", BABYVAX.caretAfterDigits("2024-05-15", 4), 5);
eq("caret 5자리", BABYVAX.caretAfterDigits("2024-05-15", 5), 6);
eq("caret 6자리(하이픈 뒤)", BABYVAX.caretAfterDigits("2024-05-15", 6), 8);
eq("caret 8자리(끝)", BABYVAX.caretAfterDigits("2024-05-15", 8), 10);
eq("caret '2024-' 4자리", BABYVAX.caretAfterDigits("2024-", 4), 5);
eq("caret '2024-05-' 6자리", BABYVAX.caretAfterDigits("2024-05-", 6), 8);

// edit: 타이핑 시뮬레이션(한 글자씩) — 항상 끝에 커서, 값은 formatDigits(입력숫자)
var st = {value: "", digits: ""};
var typed = "20240515";
var buf = "";
for (var i = 0; i < typed.length; i++) {
  var raw = st.value + typed.charAt(i);
  var caret = raw.length;
  st = BABYVAX.edit(st, raw, caret);
  buf += typed.charAt(i);
  eq("타이핑 " + (i+1) + "자리 값", st.value, BABYVAX.formatDigits(buf));
  eq("타이핑 " + (i+1) + "자리 커서=끝", st.caret, st.value.length);
}
eq("타이핑 완료 digits", st.digits, "20240515");

// edit: 붙여넣기 변형
var pastes = ["20240515", "2024-05-15", "2024.05.15", "2024/05/15", "2024 05 15"];
for (var p = 0; p < pastes.length; p++) {
  var r = BABYVAX.edit({value: "", digits: ""}, pastes[p], pastes[p].length);
  eq("붙여넣기 " + pastes[p] + " 값", r.value, "2024-05-15");
  eq("붙여넣기 " + pastes[p] + " 커서", r.caret, 10);
  eq("붙여넣기 " + pastes[p] + " digits", r.digits, "20240515");
}

// edit: 하이픈 위에서 백스페이스 — 하이픈이 막지 않고 앞 숫자를 지운다
var full = {value: "2024-05-15", digits: "20240515"};
var b1 = BABYVAX.edit(full, "202405-15", 4);      // "2024-|05-15"에서 백스페이스(첫 하이픈 삭제)
eq("첫 하이픈 백스페이스 값", b1.value, "2020-51-5");
eq("첫 하이픈 백스페이스 커서", b1.caret, 3);
eq("첫 하이픈 백스페이스 digits", b1.digits, "2020515");
var b2 = BABYVAX.edit(full, "2024-0515", 7);      // "2024-05-|15"에서 백스페이스(둘째 하이픈 삭제)
eq("둘째 하이픈 백스페이스 값", b2.value, "2024-01-5");
eq("둘째 하이픈 백스페이스 커서", b2.caret, 6);
eq("둘째 하이픈 백스페이스 digits", b2.digits, "2024015");
// 끝에서 백스페이스
var b3 = BABYVAX.edit(full, "2024-05-1", 9);
eq("끝 백스페이스 값", b3.value, "2024-05-1");
eq("끝 백스페이스 커서", b3.caret, 9);
// 4자리 직후 자동 하이픈 상태에서 백스페이스
var b4 = BABYVAX.edit({value: "2024-", digits: "2024"}, "2024", 4);
eq("자동 하이픈 백스페이스 값", b4.value, "202");
eq("자동 하이픈 백스페이스 커서", b4.caret, 3);
// 8자리 꽉 찬 상태에서 9번째 숫자/글자 입력 → 무시
var b5 = BABYVAX.edit(full, "2024-05-159", 11);
eq("9번째 숫자 무시 값", b5.value, "2024-05-15");
eq("9번째 숫자 무시 커서", b5.caret, 10);
var b6 = BABYVAX.edit(full, "2024-05-15a", 11);
eq("글자 입력 무시 값", b6.value, "2024-05-15");
eq("글자 입력 무시 커서", b6.caret, 10);
// 중간 삽입
var b7 = BABYVAX.edit({value: "2024-05-1", digits: "2024051"}, "2024-095-1", 7);
eq("중간 삽입 값", b7.value, "2024-09-51");
eq("중간 삽입 커서(6자리째 뒤 하이픈 건너뜀)", b7.caret, 8);
// 전체 선택 후 새로 입력
var b8 = BABYVAX.edit(full, "2", 1);
eq("전체 선택 후 입력 값", b8.value, "2");
eq("전체 선택 후 입력 커서", b8.caret, 1);
eq("전체 선택 후 입력 digits", b8.digits, "2");

// validate
function v(input, today) { return BABYVAX.validate(input, today || "2026-12-31"); }
eq("v 8자리 숫자", v("20240515").ok, true);
eq("v 8자리 iso", v("20240515").iso, "2024-05-15");
eq("v 구분자 -", v("2024-05-15").iso, "2024-05-15");
eq("v 구분자 .", v("2024.05.15").iso, "2024-05-15");
eq("v 구분자 /", v("2024/05/15").iso, "2024-05-15");
eq("v ok 메시지", v("20240515").message, "2024년 5월 15일생으로 계산했어요.");
eq("v 빈값 code", v("").code, "empty");
eq("v 7자리 incomplete", v("2024051").code, "incomplete");
eq("v 7자리 메시지", v("2024051").message, "예: 20240515처럼 8자리 숫자로 입력해 주세요. (7/8자리)");
eq("v 2월 30일 차단 code", v("20250230").code, "day");
eq("v 2월 30일 메시지", v("20250230").message, "2025년 02월은 28일까지예요. 02월 30일은 없는 날짜예요.");
eq("v 윤년 2024-02-29 통과", v("20240229").ok, true);
eq("v 평년 2023-02-29 차단", v("20230229").code, "day");
eq("v 세기 윤년 2000-02-29 통과", v("20000229").ok, true);
eq("v 세기 평년 1900-02-29 차단", v("19000229").code, "day");
eq("v 4월 31일 차단", v("20240431").code, "day");
eq("v 4월 31일 메시지", v("20240431").message, "2024년 04월은 30일까지예요. 04월 31일은 없는 날짜예요.");
eq("v 12월 31일 통과", v("20241231").ok, true);
eq("v 13월 차단", v("20241301").code, "month");
eq("v 00월 차단", v("20240015").code, "month");
eq("v 00일 차단", v("20240500").code, "day");
eq("v 1899년 차단", v("18991231").code, "year");
eq("v 1900-01-01 통과", v("19000101").ok, true);
eq("v 오늘 통과", v("20261231").ok, true);
eq("v 미래 차단", v("20270101").code, "future");
eq("v 미래 메시지", v("20270101").message, "오늘 이후 날짜는 생년월일로 입력할 수 없어요.");
eq("v 내일이면 통과", v("20270101", "2027-01-01").ok, true);
eq("v daysInMonth 2024-02", BABYVAX.daysInMonth(2024, 2), 29);
eq("v daysInMonth 2025-02", BABYVAX.daysInMonth(2025, 2), 28);
eq("v daysInMonth 2025-04", BABYVAX.daysInMonth(2025, 4), 30);
return out;
"""

ctx = quickjs.Context()
ctx.eval(m.group(1))
res = json.loads(ctx.eval("JSON.stringify((function(){" + LOGIC_TESTS + "})())"))
for r in res:
    ok("[logic] " + r["label"], r["ok"], "got=%s want=%s" % (r["got"], r["want"]))

# ───────────────────────── 2. 페이지 스크립트 + DOM shim ─────────────────────────
sm = re.search(r"<script>(.*?)</script>", html, re.S)
ok("인라인 스크립트 추출", bool(sm))
script = sm.group(1)

SHIM = r"""
var __els = {};
var __listeners = {};
function __El(id, tag) {
  this.id = id || "";
  this.tagName = String(tag || "div").toUpperCase();
  this.value = "";
  this.textContent = "";
  this.innerHTML = "";
  this.className = "";
  this.style = {};
  this.attrs = {};
  this.listeners = {};
  this.children = [];
  this.selectionStart = 0;
  this.selectionEnd = 0;
  this.focused = false;
  this.max = "";
  this.classList = { add: function () {}, remove: function () {} };
}
__El.prototype.addEventListener = function (type, fn) {
  if (!this.listeners[type]) this.listeners[type] = [];
  this.listeners[type].push(fn);
};
__El.prototype.fire = function (type, ev) {
  ev = ev || {};
  if (!ev.preventDefault) ev.preventDefault = function () {};
  var ls = this.listeners[type] || [];
  for (var i = 0; i < ls.length; i++) ls[i].call(this, ev);
};
__El.prototype.setAttribute = function (k, v) { this.attrs[k] = String(v); };
__El.prototype.getAttribute = function (k) { return this.attrs[k] === undefined ? null : this.attrs[k]; };
__El.prototype.appendChild = function (c) { this.children.push(c); return c; };
__El.prototype.focus = function () { this.focused = true; };
__El.prototype.setSelectionRange = function (a, b) { this.selectionStart = a; this.selectionEnd = b; };
__El.prototype.showPicker = function () { this.__pickerOpened = (this.__pickerOpened || 0) + 1; };

var __IDS = ["dob","dob-picker","dob-msg","cal-wrap","calc-btn","sample-btn","reset-btn","age-badge","stat-done","stat-pending","stat-food","stat-food-sub","progress-fill","vax-groups","food-stages","panel-vax","panel-food","panel-links"];
for (var i = 0; i < __IDS.length; i++) __els[__IDS[i]] = new __El(__IDS[i], "div");

var document = {
  getElementById: function (id) { if (!__els[id]) __els[id] = new __El(id, "div"); return __els[id]; },
  createElement: function (tag) { return new __El("", tag); },
  querySelectorAll: function () { return []; }
};
var window = { scrollTo: function () {} };
var __store = {};
var localStorage = {
  getItem: function (k) { return Object.prototype.hasOwnProperty.call(__store, k) ? __store[k] : null; },
  setItem: function (k, v) { __store[k] = String(v); },
  removeItem: function (k) { delete __store[k]; }
};
var __R = [];
function chk(label, cond, got, want) { __R.push({label: label, ok: !!cond, got: String(got), want: String(want)}); }
function todayParts() { var n = new Date(); return {y: n.getFullYear(), m: n.getMonth() + 1, d: n.getDate()}; }
function p2(n) { return (n < 10 ? "0" : "") + n; }
function todayISO() { var t = todayParts(); return t.y + "-" + p2(t.m) + "-" + p2(t.d); }
function typeChar(ch) {
  var el = __els["dob"];
  var v = el.value; var c = el.selectionStart;
  el.value = v.slice(0, c) + ch + v.slice(c);
  el.selectionStart = el.selectionEnd = c + ch.length;
  el.fire("input", {});
}
function typeStr(s) { for (var i = 0; i < s.length; i++) typeChar(s.charAt(i)); }
function backspaceAt(caret) {
  var el = __els["dob"];
  var v = el.value;
  el.value = v.slice(0, caret - 1) + v.slice(caret);
  el.selectionStart = el.selectionEnd = caret - 1;
  el.fire("input", {});
}
function paste(s) {
  var el = __els["dob"];
  el.value = s; el.selectionStart = el.selectionEnd = s.length;
  el.fire("input", {});
}
function setCaret(c) { __els["dob"].selectionStart = __els["dob"].selectionEnd = c; }
function dom() { return __els["dob"].value; }
function caret() { return __els["dob"].selectionStart; }
function msg() { return __els["dob-msg"].textContent; }
function msgCls() { return __els["dob-msg"].className; }
function badge() { return __els["age-badge"].textContent; }
function stored() { return localStorage.getItem("baby_dob"); }
function click(id) { __els[id].fire("click", {}); }
"""

FLOW_TESTS = r"""
// ── A. 첫 로드: 빈 상태
chk("A1 첫 로드 값 빈칸", dom() === "", dom(), "");
chk("A2 첫 로드 배지 미입력", badge() === "미입력", badge(), "미입력");
chk("A3 첫 로드 안내문 없음", msg() === "", msg(), "");
chk("A4 달력 max=오늘", __els["dob-picker"].max === todayISO(), __els["dob-picker"].max, todayISO());
chk("A5 초기 완료수 0/36", __els["stat-done"].innerHTML.indexOf("0<span>/ 36</span>") === 0, __els["stat-done"].innerHTML, "0<span>/ 36</span>");

// ── B. 숫자만 쳐도 자동 포맷 + 8자리 완성 시 버튼 없이 즉시 계산
typeStr("2024");
chk("B1 4자리 뒤 하이픈 자동", dom() === "2024-" && caret() === 5, dom() + " / caret " + caret(), "2024- / caret 5");
typeStr("05");
chk("B2 6자리 뒤 하이픈 자동", dom() === "2024-05-" && caret() === 8, dom() + " / caret " + caret(), "2024-05- / caret 8");
chk("B3 6자리 시점 미완료 안내", msg() === "예: 20240515처럼 8자리 숫자로 입력해 주세요. (6/8자리)", msg(), "hint (6/8자리)");
chk("B4 6자리 시점 배지 아직 미입력", badge() === "미입력", badge(), "미입력");
typeStr("15");
chk("B5 8자리 완성 값", dom() === "2024-05-15", dom(), "2024-05-15");
chk("B6 8자리 완성 커서 끝", caret() === 10, caret(), 10);
chk("B7 버튼 없이 즉시 저장", stored() === "2024-05-15", stored(), "2024-05-15");
chk("B8 즉시 계산 배지", /^생후 \d+개월 \d+일$/.test(badge()), badge(), "생후 N개월 N일");
chk("B9 즉시 계산 안내", msg() === "2024년 5월 15일생으로 계산했어요." && msgCls() === "dob-msg ok", msg() + " / " + msgCls(), "ok msg");
chk("B10 계산 결과 반영(완료수 유지)", __els["stat-done"].innerHTML.indexOf("0<span>/ 36</span>") === 0, __els["stat-done"].innerHTML, "0/36");
chk("B11 달력 입력칸 동기화", __els["dob-picker"].value === "2024-05-15", __els["dob-picker"].value, "2024-05-15");

// ── C. 하이픈 위 백스페이스 — 하이픈에 막히지 않고 앞 숫자가 지워진다
setCaret(5);            // "2024-|05-15"
backspaceAt(5);
chk("C1 첫 하이픈 백스페이스 값", dom() === "2020-51-5", dom(), "2020-51-5");
chk("C2 첫 하이픈 백스페이스 커서", caret() === 3, caret(), 3);
chk("C3 7자리 되면 미완료 안내", msg() === "예: 20240515처럼 8자리 숫자로 입력해 주세요. (7/8자리)", msg(), "hint (7/8자리)");
chk("C4 7자리 동안 직전 계산 유지", stored() === "2024-05-15" && badge() !== "미입력", stored() + " / " + badge(), "2024-05-15 유지");
typeChar("4");
chk("C5 이어 치면 원래 날짜 복원 값", dom() === "2024-05-15", dom(), "2024-05-15");
chk("C6 이어 치면 원래 날짜 복원 커서", caret() === 5, caret(), 5);
chk("C7 복원 후 ok 안내", msgCls() === "dob-msg ok", msgCls(), "dob-msg ok");
setCaret(10); backspaceAt(10);
chk("C8 끝 백스페이스", dom() === "2024-05-1" && caret() === 9, dom() + " / caret " + caret(), "2024-05-1 / 9");
typeChar("5");
chk("C9 끝에 다시 입력 복원", dom() === "2024-05-15" && caret() === 10, dom() + " / caret " + caret(), "2024-05-15 / 10");

// ── D. 붙여넣기 변형
click("reset-btn");
paste("2024.05.15");
chk("D1 점 구분 붙여넣기", dom() === "2024-05-15" && stored() === "2024-05-15" && msgCls() === "dob-msg ok", dom() + " / " + stored(), "2024-05-15");
click("reset-btn");
paste("2024/05/15");
chk("D2 슬래시 구분 붙여넣기", dom() === "2024-05-15" && stored() === "2024-05-15", dom() + " / " + stored(), "2024-05-15");
click("reset-btn");
paste("20240515");
chk("D3 숫자만 붙여넣기", dom() === "2024-05-15" && stored() === "2024-05-15", dom() + " / " + stored(), "2024-05-15");
click("reset-btn");
paste("2024-05-15");
chk("D4 ISO 붙여넣기", dom() === "2024-05-15" && stored() === "2024-05-15", dom() + " / " + stored(), "2024-05-15");

// ── E. 잘못된 날짜(2월 30일 등) 즉시 안내, 저장·계산 안 함
click("reset-btn");
paste("20250230");
chk("E1 2월 30일 값 표시", dom() === "2025-02-30", dom(), "2025-02-30");
chk("E2 2월 30일 오류 메시지", msg() === "2025년 02월은 28일까지예요. 02월 30일은 없는 날짜예요." && msgCls() === "dob-msg err", msg() + " / " + msgCls(), "err msg");
chk("E3 2월 30일 저장 안 함", stored() === null, stored(), "null");
chk("E4 2월 30일 배지 미입력", badge() === "미입력", badge(), "미입력");
paste("20240229");
chk("E5 윤년 2/29 통과", stored() === "2024-02-29" && msgCls() === "dob-msg ok", stored() + " / " + msgCls(), "2024-02-29 ok");
click("reset-btn");
paste("20241301");
chk("E6 13월 오류", msgCls() === "dob-msg err" && msg() === "달은 01~12 사이로 입력해 주세요.", msg(), "month err");
click("reset-btn");
paste("18991231");
chk("E7 1899년 오류", msgCls() === "dob-msg err" && msg() === "연도는 1900년 이후로 입력해 주세요.", msg(), "year err");
click("reset-btn");
var tp = todayParts();
var tomorrow = new Date(tp.y, tp.m - 1, tp.d + 1);
var tIso = tomorrow.getFullYear() + "-" + p2(tomorrow.getMonth() + 1) + "-" + p2(tomorrow.getDate());
paste(tIso.replace(/-/g, ""));
chk("E8 내일 날짜(미래) 차단", msgCls() === "dob-msg err" && msg() === "오늘 이후 날짜는 생년월일로 입력할 수 없어요.", msg(), "future err");
chk("E9 미래 날짜 저장 안 함", stored() === null, stored(), "null");
click("reset-btn");
paste(todayISO().replace(/-/g, ""));
chk("E10 오늘 날짜는 허용", stored() === todayISO() && msgCls() === "dob-msg ok", stored() + " / " + msgCls(), todayISO() + " ok");

// ── F. 계산 버튼
click("reset-btn");
typeStr("2024051");
chk("F1 7자리 상태", dom() === "2024-05-1" && msg().indexOf("(7/8자리)") > 0, msg(), "hint 7/8");
click("calc-btn");
chk("F2 미완료에서 계산 버튼 → 안내 유지+입력칸 포커스", msg().indexOf("(7/8자리)") > 0 && stored() === null && __els["dob"].focused === true, msg() + " / focused " + __els["dob"].focused, "hint + focus");
typeChar("5");
chk("F3 이어 완성하면 즉시 계산", stored() === "2024-05-15" && msgCls() === "dob-msg ok", stored(), "2024-05-15");
click("reset-btn");
__els["dob"].value = "2024.05.15"; setCaret(10);   // input 이벤트 없이 값이 들어온 상황(자동완성 등)
chk("F4 계산 버튼 누르기 전 잠시 저속 저장", stored() === null && badge() === "미입력", stored(), "null");
click("calc-btn");
chk("F5 계산 버튼으로 포맷+계산", dom() === "2024-05-15" && stored() === "2024-05-15" && msgCls() === "dob-msg ok", dom() + " / " + stored(), "2024-05-15");
__els["dob"].value = "2024-05-2"; setCaret(9);
__els["dob"].fire("keydown", {key: "Enter"});
chk("F6 Enter로도 검증·안내", msg().indexOf("(7/8자리)") > 0, msg(), "hint 7/8");
click("reset-btn");

// ── G. 보조 달력(input type=date)에서 고르기
__els["dob-picker"].value = "2024-08-20";
__els["dob-picker"].fire("change", {});
chk("G1 달력 선택 값 반영", dom() === "2024-08-20" && stored() === "2024-08-20", dom() + " / " + stored(), "2024-08-20");
chk("G2 달력 선택 안내", msg() === "2024년 8월 20일생으로 계산했어요." && msgCls() === "dob-msg ok", msg(), "ok msg");
chk("G3 달력 선택 후 배지 계산", /^생후 \d+개월 \d+일$/.test(badge()), badge(), "생후 N개월 N일");
__els["dob"].value = "2024-09-03"; setCaret(10);
__els["dob-picker"].value = "";
__els["dob-picker"].fire("change", {});
chk("G4 달력 취소(빈 값)는 무시", stored() === "2024-08-20", stored(), "2024-08-20");
click("cal-wrap");
chk("G5 달력 아이콘 탭 → showPicker 호출", (__els["dob-picker"].__pickerOpened || 0) === 1, __els["dob-picker"].__pickerOpened, 1);

// ── H. 예시 날짜·초기화
click("sample-btn");
chk("H1 예시 날짜", dom() === "2026-06-01" && stored() === "2026-06-01" && msgCls() === "dob-msg ok", dom() + " / " + stored(), "2026-06-01");
localStorage.setItem("vax_done_hepb1", "1");
localStorage.setItem("vax_date_hepb1", "2026.06.02");
click("reset-btn");
chk("H2 초기화 입력칸", dom() === "" && __els["dob-picker"].value === "", dom(), "");
chk("H3 초기화 저장소", stored() === null && localStorage.getItem("vax_done_hepb1") === null && localStorage.getItem("vax_date_hepb1") === null, stored(), "null");
chk("H4 초기화 배지·안내", badge() === "미입력" && msg() === "" && msgCls() === "dob-msg", badge() + " / " + msg(), "미입력 / empty");

// ── I. 전체 지우기·전체 선택 후 새 입력·9번째 숫자 무시
typeStr("20240515");
for (var k = 0; k < 12 && __els["dob"].value !== ""; k++) { var L = __els["dob"].value.length; setCaret(L); backspaceAt(L); }
chk("I1 끝에서 계속 백스페이스(하이픈 포함) → 전부 지워지면 미입력 복귀", dom() === "" && stored() === null && badge() === "미입력" && msg() === "", dom() + " / " + stored() + " / " + badge() + " / " + msg(), "empty");
typeStr("20240515");
__els["dob"].value = "2"; setCaret(1); __els["dob"].fire("input", {});   // 전체 선택 후 '2' 입력
chk("I2 전체 선택 후 새 입력 = 1자리부터", dom() === "2" && msg().indexOf("(1/8자리)") > 0, dom() + " / " + msg(), "2 / (1/8자리)");
typeStr("0250101");
chk("I3 새 날짜 완성 즉시 계산", dom() === "2025-01-01" && stored() === "2025-01-01", dom() + " / " + stored(), "2025-01-01");
setCaret(10);
typeChar("9");
chk("I4 9번째 숫자 무시", dom() === "2025-01-01" && caret() === 10, dom() + " / " + caret(), "2025-01-01 / 10");
typeChar("a");
chk("I5 글자 입력 무시", dom() === "2025-01-01" && caret() === 10, dom() + " / " + caret(), "2025-01-01 / 10");

return __R;
"""

ctx2 = quickjs.Context()
ctx2.eval(SHIM)
try:
    ctx2.eval(script)
except Exception as e:  # noqa: BLE001
    ok("DOM shim 위에서 페이지 스크립트 실행", False, str(e))
    res2 = []
else:
    res2 = json.loads(ctx2.eval("JSON.stringify((function(){" + FLOW_TESTS + "})())"))
    for r in res2:
        ok("[flow] " + r["label"], r["ok"], "got=%s want=%s" % (r["got"], r["want"]))

# ───────────────────────── 3. 저장값 복원(호환) 시나리오 ─────────────────────────
def restore_case(saved, label, check_js):
    c = quickjs.Context()
    c.eval(SHIM)
    c.eval('localStorage.setItem("baby_dob", %s);' % json.dumps(saved))
    c.eval(script)
    return json.loads(c.eval("JSON.stringify((function(){" + check_js + "})())"))


CASES = [
    ("2024-05-15", "예전 ISO 저장값 복원", 'return {ok: dom() === "2024-05-15" && badge() !== "미입력" && msgCls() === "dob-msg ok" && __els["dob-picker"].value === "2024-05-15", got: dom() + " / " + badge() + " / " + msgCls()};'),
    ("2024.05.15", "점 구분 저장값도 호환 복원", 'return {ok: dom() === "2024-05-15" && badge() !== "미입력", got: dom() + " / " + badge()};'),
    ("20240515", "숫자만 저장값도 호환 복원", 'return {ok: dom() === "2024-05-15" && badge() !== "미입력", got: dom() + " / " + badge()};'),
    ("2025-03-10", "저장값+체크기록 유지", 'return {ok: dom() === "2025-03-10" && __els["stat-done"].innerHTML.indexOf("1<span>/ 36</span>") === 0, got: dom() + " / " + __els["stat-done"].innerHTML};'),
    ("2025-02-30", "깨진 저장값(없는 날짜)은 오류 안내 후 미계산", 'return {ok: dom() === "2025-02-30" && msgCls() === "dob-msg err" && badge() === "미입력" && stored() !== null, got: dom() + " / " + msg() + " / " + badge()};'),
    ("abc", "숫자 없는 깨진 저장값은 무시", 'return {ok: dom() === "" && badge() === "미입력" && msg() === "", got: dom() + " / " + msg()};'),
]
for saved, label, js in CASES:
    c = quickjs.Context()
    c.eval(SHIM)
    c.eval('localStorage.setItem("baby_dob", %s);' % json.dumps(saved))
    if saved == "2025-03-10":
        c.eval('localStorage.setItem("vax_done_hepb1", "1");')
    c.eval(script)
    r = json.loads(c.eval("JSON.stringify((function(){" + js + "})())"))
    ok("[restore] " + label, r["ok"], r["got"])

print()
print("총 %d개 검사, 실패 %d개" % (checks, len(fails)))
if fails:
    print("실패 목록:")
    for f in fails:
        print("  - " + f)
    sys.exit(1)
print("전부 통과")
