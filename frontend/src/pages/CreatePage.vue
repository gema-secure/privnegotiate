<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { showConfirmDialog, showToast } from "vant";
import AppIcon from "../components/AppIcon.vue";
import PublicHeader from "../components/PublicHeader.vue";
import QrCode from "../components/QrCode.vue";
import { api, errorMessage } from "../api";
import { parseYuan, yuan } from "../format";
import {
  CSV_TEMPLATE,
  MAX_CANDIDATES,
  MIN_CANDIDATES,
  parseMenuJson,
  parseMenuText,
  trimByPrice,
  trimEvenlyByCategory,
  type ParsedAttribute,
  type ParsedMenuRow,
} from "../menuImport";
import { listMenus, removeMenu, saveMenu, type MenuTemplate } from "../menuLibrary";
import { presetByKey, SCENARIO_PRESETS, type ScenarioPreset } from "../scenario";
import { getSession, saveSession, session } from "../session";
import type { AttributeState, ScenarioKey } from "../types";

interface DraftRow {
  key: number;
  name: string;
  cost: string;
  category: string;
  attributes: ParsedAttribute[];
}

const ATTR_STATES: AttributeState[] = ["present", "absent", "unknown"];
const ATTR_STATE_LABEL: Record<AttributeState, string> = {
  present: "含",
  absent: "不含",
  unknown: "未知",
};
const ATTR_OPTION_LABEL: Record<AttributeState, string> = {
  present: "已知含",
  absent: "已知不含",
  unknown: "未知（待确认）",
};

const MIN_MEMBERS = 3;
const MAX_MEMBERS = 15;

const router = useRouter();
const route = useRoute();
const step = ref(1);
const error = ref("");
const submitting = ref(false);
const created = ref<{ id: number; link: string } | null>(null);
const replayedFrom = ref<number | null>(null);

const form = reactive({
  title: "",
  initiatorName: "",
  memberCount: 3,
  budget: "",
  count: 6,
  rounds: 4,
});

const rows = ref<DraftRow[]>([]);
const fileInput = ref<HTMLInputElement | null>(null);
const ocrInput = ref<HTMLInputElement | null>(null);
const importText = ref("");
const showPaste = ref(false);
const importError = ref("");
const importNotice = ref("");
const importing = ref(false);
const ocrBusy = ref(false);
const ocrModel = ref("");
const ocrCredential = ref("");

const templates = ref<MenuTemplate[]>([]);
const templateName = ref("");
const showTemplates = ref(false);
const trimTarget = ref(MAX_CANDIDATES);

const presets = SCENARIO_PRESETS;
const activeScenarioKey = ref<ScenarioKey>(
  presetByKey(String(route.query.scenario ?? ""))?.key ?? "generic",
);
const titlePlaceholder = computed(() => {
  const preset = presetByKey(activeScenarioKey.value);
  return preset ? preset.titlePlaceholder : "例如：周末团建 / 家庭采购";
});

async function fillScenario(preset: ScenarioPreset) {
  if (filledRows.value.length) {
    try {
      await showConfirmDialog({
        title: "替换当前候选",
        message: `将用「${preset.label}」示例候选（${preset.rows.length} 项）替换当前已填写的 ${filledRows.value.length} 项。`,
        confirmButtonText: "替换",
      });
    } catch {
      return;
    }
  }
  nextKey = 0;
  rows.value = preset.rows.map((row) => {
    nextKey += 1;
    return {
      key: nextKey,
      name: row.name,
      cost: row.price,
      category: row.category,
      attributes: (row.attributes ?? []).map((attribute) => ({ ...attribute })),
    };
  });
  if (!form.budget) form.budget = String(preset.budgetYuan);
  form.count = preset.count;
  activeScenarioKey.value = preset.key;
  importError.value = "";
  importNotice.value = `已填入「${preset.label}」示例候选 ${preset.rows.length} 项，可继续增删改；预算与数量已按该场景建议预填。`;
  showToast(`已填入${preset.label}示例`);
}

let nextKey = 1;

const budgetCents = computed(() => parseYuan(form.budget));
const categories = computed(() => [
  ...new Set(rows.value.map((row) => row.category.trim()).filter(Boolean)),
]);
const filledRows = computed(() =>
  rows.value.filter((row) => row.name.trim() || row.cost.trim() || row.category.trim()),
);

function addRow() {
  if (rows.value.length >= 30) return;
  nextKey += 1;
  rows.value.push({ key: nextKey, name: "", cost: "", category: "", attributes: [] });
}

function removeRow(key: number) {
  rows.value = rows.value.filter((row) => row.key !== key);
}

async function applyImported(parsed: ParsedMenuRow[]) {
  if (parsed.length > 200) {
    importError.value = `共读到 ${parsed.length} 项，单次最多处理 200 项。请先在菜单中删减后再导入。`;
    return false;
  }
  if (filledRows.value.length) {
    try {
      await showConfirmDialog({
        title: "替换当前候选",
        message: `导入的 ${parsed.length} 项将替换当前已填写的 ${filledRows.value.length} 项。`,
        confirmButtonText: "导入并替换",
      });
    } catch {
      return false;
    }
  }
  nextKey = 0;
  rows.value = parsed.map((row) => {
    nextKey += 1;
    return {
      key: nextKey,
      name: row.name,
      cost: row.price,
      category: row.category,
      attributes: row.attributes ?? [],
    };
  });
  importError.value = "";
  importNotice.value =
    parsed.length > MAX_CANDIDATES
      ? `已导入 ${parsed.length} 项，超过 ${MAX_CANDIDATES} 项上限。请用下方裁剪助手保留 ${MIN_CANDIDATES}–${MAX_CANDIDATES} 项。`
      : `已导入 ${parsed.length} 项。可直接修改，或删减到本次协商需要的范围。`;
  showToast(`已导入 ${parsed.length} 项候选`);
  return true;
}

async function finishParse(result: { rows: ParsedMenuRow[]; errors: string[] }) {
  if (result.errors.length) {
    importError.value = result.errors.slice(0, 5).join(" ");
    if (result.errors.length > 5) {
      importError.value += ` 另有 ${result.errors.length - 5} 处问题。`;
    }
    if (!result.rows.length) return;
    try {
      await showConfirmDialog({ title: "导入有效候选",
        message: `可导入 ${result.rows.length} 项，跳过 ${result.errors.length} 处问题。${importError.value}`,
        confirmButtonText: "仅导入有效项" });
    } catch { return; }
  }
  if (!result.rows.length) {
    importError.value = "没有解析到可用的候选行。";
    return;
  }
  const applied = await applyImported(result.rows);
  if (applied && result.errors.length) importNotice.value += ` 已跳过 ${result.errors.length} 处问题。`;
}

async function onFileChange(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  importError.value = "";
  importNotice.value = "";
  if (file.size > 1_000_000) {
    importError.value = "文件超过 1MB，请精简后再导入。";
    input.value = "";
    return;
  }
  importing.value = true;
  try {
    const text = await file.text();
    const isJson = file.name.toLowerCase().endsWith(".json") || /^\s*[[{]/.test(text);
    finishParse(isJson ? parseMenuJson(text) : parseMenuText(text));
  } catch {
    importError.value = "文件读取失败，请确认文件未损坏。";
  } finally {
    importing.value = false;
    input.value = "";
  }
}

function readAsDataUrl(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result ?? ""));
    reader.onerror = () => reject(new Error("图片读取失败"));
    reader.readAsDataURL(file);
  });
}

async function onOcrChange(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  if (!file) return;
  importError.value = "";
  importNotice.value = "";
  ocrModel.value = "";
  if (!/^image\/(jpeg|png|webp)$/.test(file.type)) {
    importError.value = "仅支持 JPG、PNG、WebP 格式的菜单截图。";
    input.value = "";
    return;
  }
  if (file.size > 6 * 1024 * 1024) {
    importError.value = "截图超过 6MB，请压缩或只截取菜单区域后重试。";
    input.value = "";
    return;
  }
  ocrBusy.value = true;
  try {
    const credential = ocrCredential.value.trim() || session.current?.token;
    if (!credential) {
      importError.value = "截图识别需要已有成员身份或组织者提供的识别凭证；也可使用文本导入。";
      return;
    }
    const dataUrl = await readAsDataUrl(file);
    const base64 = dataUrl.split(",", 2)[1] ?? "";
    const result = await api.parseMenuImage(
      base64,
      file.type as "image/jpeg" | "image/png" | "image/webp",
      credential,
    );
    ocrModel.value = result.model;
    await applyImported(
      result.items.map((item) => ({
        name: item.name,
        price: item.price,
        category: item.category,
        attributes: (item.attributes ?? []).map((attribute) => ({
          key: attribute.key,
          state: attribute.state as AttributeState,
        })),
      })),
    );
    if (result.warnings.length) {
      importNotice.value += ` ${result.warnings.slice(0, 3).join(" ")}`;
    }
  } catch (err) {
    importError.value = errorMessage(err);
  } finally {
    ocrBusy.value = false;
    input.value = "";
  }
}

function refreshTemplates() {
  templates.value = listMenus();
}

function saveCurrentTemplate() {
  if (!rows.value.length) {
    importError.value = "当前没有可保存的候选。";
    return;
  }
  saveMenu(
    templateName.value || form.title || "未命名菜单",
    rows.value.map((row) => ({ name: row.name, price: row.cost, category: row.category })),
  );
  templateName.value = "";
  refreshTemplates();
  showTemplates.value = true;
  showToast("菜单模板已保存");
}

function loadTemplate(template: MenuTemplate) {
  nextKey = 0;
  rows.value = template.rows.map((row) => {
    nextKey += 1;
    return {
      key: nextKey,
      name: row.name,
      cost: row.price,
      category: row.category,
      attributes: [],
    };
  });
  importError.value = "";
  importNotice.value = `已载入模板「${template.name}」，共 ${template.rows.length} 项。`;
  showToast("已载入菜单模板");
}

function deleteTemplate(template: MenuTemplate) {
  removeMenu(template.id);
  refreshTemplates();
}

const categoryCounts = computed(() => {
  const counts = new Map<string, number>();
  for (const row of rows.value) {
    const key = row.category.trim() || "未分类";
    counts.set(key, (counts.get(key) ?? 0) + 1);
  }
  return [...counts.entries()].sort((left, right) => right[1] - left[1]);
});

const overLimit = computed(() => rows.value.length > MAX_CANDIDATES);

/* ---------- 三态属性录入 ---------- */
const openAttrRow = ref<number | null>(null);
const attrKeyInput = ref("");
const attrStateInput = ref<AttributeState>("present");

function toggleAttrEditor(rowKey: number) {
  openAttrRow.value = openAttrRow.value === rowKey ? null : rowKey;
  attrKeyInput.value = "";
  attrStateInput.value = "present";
}

function addAttribute(row: DraftRow) {
  const key = attrKeyInput.value.trim();
  if (!key) {
    showToast("请填写属性名，例如「辣」「素食」");
    return;
  }
  if (key.length > 64) {
    showToast("属性名最多 64 个字符");
    return;
  }
  if (row.attributes.some((item) => item.key === key)) {
    showToast(`「${row.name || "该候选"}」已有属性「${key}」`);
    return;
  }
  row.attributes.push({ key, state: attrStateInput.value });
  attrKeyInput.value = "";
}

function cycleAttribute(row: DraftRow, index: number) {
  const current = row.attributes[index];
  const next = ATTR_STATES[(ATTR_STATES.indexOf(current.state) + 1) % ATTR_STATES.length];
  row.attributes[index] = { ...current, state: next };
}

function removeAttribute(row: DraftRow, index: number) {
  row.attributes = row.attributes.filter((_, position) => position !== index);
}

function attributeCoverage(): { marked: number; total: number } {
  const total = rows.value.length;
  const marked = rows.value.filter((row) => row.attributes.length > 0).length;
  return { marked, total };
}

function applyTrim(strategy: "even" | "price") {
  if (!overLimit.value) {
    showToast("当前候选已在 30 项以内");
    return;
  }
  const target = Math.min(
    MAX_CANDIDATES,
    Math.max(MIN_CANDIDATES, Math.round(trimTarget.value) || MAX_CANDIDATES),
  );
  const source = rows.value.map((row) => ({
    name: row.name,
    price: row.cost,
    category: row.category,
  }));
  const indexOf = new Map(source.map((item, index) => [item, index]));
  const kept = strategy === "even" ? trimEvenlyByCategory(source, target) : trimByPrice(source, target);
  const keepKeys = new Set(
    kept.map((item) => rows.value[indexOf.get(item) ?? 0].key),
  );
  const before = rows.value.length;
  rows.value = rows.value.filter((row) => keepKeys.has(row.key));
  importNotice.value = `裁剪助手已从 ${before} 项中保留 ${rows.value.length} 项，仍可继续手动增删。`;
}

async function prefillFromPrevious() {
  const from = Number(route.query.from);
  if (!Number.isInteger(from) || from <= 0) return;
  try {
    const identity = getSession(from);
    if (!identity) {
      error.value = "请使用原协商的成员身份读取候选与条件。";
      return;
    }
    const pub = await api.publicView(from, identity.token);
    replayedFrom.value = from;
    form.title = pub.title;
    activeScenarioKey.value = pub.scenario_key;
    form.budget = yuan(pub.conditions.budget_cents);
    form.count = pub.conditions.exact_count;
    form.rounds = pub.conditions.round_limit;
    nextKey = 0;
    rows.value = pub.candidates.map((candidate) => {
      nextKey += 1;
      return {
        key: nextKey,
        name: candidate.name,
        cost: yuan(candidate.cost_cents),
        category: candidate.category,
        attributes: (candidate.attributes ?? []).map((attr) => ({
          key: attr.key,
          state: attr.state,
        })),
      };
    });
    importNotice.value = `已沿用「${pub.title}」的候选、属性与条件，确认无误后继续。`;
  } catch (err) {
    error.value = errorMessage(err);
  }
}

onMounted(() => {
  refreshTemplates();
  const fromScenario = presetByKey(String(route.query.scenario ?? ""));
  if (fromScenario && !rows.value.length) {
    void fillScenario(fromScenario);
  }
  void prefillFromPrevious();
});

function importPasted() {
  importError.value = "";
  importNotice.value = "";
  const text = importText.value.trim();
  if (!text) {
    importError.value = "请先粘贴候选内容。";
    return;
  }
  const isJson = /^[[{]/.test(text);
  finishParse(isJson ? parseMenuJson(text) : parseMenuText(text));
  if (!importError.value) showPaste.value = false;
}

function downloadTemplate() {
  const blob = new Blob([`\uFEFF${CSV_TEMPLATE}`], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "和议-候选导入模板.csv";
  anchor.click();
  URL.revokeObjectURL(url);
}

function validateStep(): string {
  if (step.value === 1) {
    if (!form.title.trim()) return "请填写这次协商的名称。";
    if (!form.initiatorName.trim() || form.initiatorName.trim().length > 32)
      return "请填写 1–32 字的发起者称呼。";
    if (
      !Number.isInteger(form.memberCount) ||
      form.memberCount < MIN_MEMBERS ||
      form.memberCount > MAX_MEMBERS
    )
      return `小组人数需为 ${MIN_MEMBERS}–${MAX_MEMBERS} 的整数。`;
    if (!Number.isFinite(budgetCents.value) || budgetCents.value < 0 || budgetCents.value > 100_000_00)
      return "请填写有效的总预算（0–100000 元）。";
    if (!Number.isInteger(form.count) || form.count < 1 || form.count > 8)
      return "目标数量需为 1–8 的整数。";
    if (!Number.isInteger(form.rounds) || form.rounds < 1 || form.rounds > 20)
      return "轮数上限需为 1–20 的整数。";
  }
  if (step.value === 2) {
    if (rows.value.length < 13 || rows.value.length > 30)
      return `请导入或填写 13–30 个候选，当前为 ${rows.value.length} 个。`;
    const names = rows.value.map((row) => row.name.trim());
    if (names.some((name) => !name)) return "请为每个候选填写名称。";
    if (new Set(names).size !== names.length) return "候选名称有重复，请使用容易区分的名称。";
    for (const row of rows.value) {
      const cents = parseYuan(row.cost);
      if (!Number.isFinite(cents) || cents < 0) return `请检查「${row.name}」的价格。`;
      if (Math.abs(Number(row.cost) * 100 - cents) > 0.0001)
        return `「${row.name}」的价格最多保留两位小数。`;
      const keys = row.attributes.map((item) => item.key.trim());
      if (keys.some((key) => !key)) return `「${row.name}」存在空属性名，请补全或删除。`;
      if (new Set(keys).size !== keys.length)
        return `「${row.name}」的属性名有重复，请合并后再继续。`;
    }
  }
  return "";
}

function next() {
  error.value = "";
  const message = validateStep();
  if (message) {
    error.value = message;
    return;
  }
  if (step.value < 3) {
    step.value += 1;
    window.scrollTo({ top: 0 });
    return;
  }
  void submit();
}

function back() {
  error.value = "";
  if (step.value === 1) {
    router.push("/");
    return;
  }
  step.value -= 1;
  window.scrollTo({ top: 0 });
}

async function submit() {
  if (submitting.value) return;
  const message = validateStep();
  if (message) {
    error.value = message;
    return;
  }
  submitting.value = true;
  try {
    const result = await api.createNegotiation({
      title: form.title.trim(),
      initiator_name: form.initiatorName.trim(),
      scenario_key: activeScenarioKey.value,
      member_count: form.memberCount,
      candidates: rows.value.map((row, index) => ({
        candidate_id: `c${String(index + 1).padStart(2, "0")}`,
        name: row.name.trim(),
        cost_cents: parseYuan(row.cost),
        category: row.category.trim() || "未分类",
        confirmed_attributes: {},
        attributes: row.attributes.map((attr) => ({
          key: attr.key.trim(),
          state: attr.state,
          source: "manual" as const,
        })),
      })),
      budget_cents: budgetCents.value,
      exact_count: form.count,
      round_limit: form.rounds,
    });
    saveSession(result.negotiation_id, {
      memberId: result.member_id,
      token: result.member_token,
      displayName: form.initiatorName.trim(),
      role: "initiator",
      inviteToken: result.invite_token,
    });
    created.value = {
      id: result.negotiation_id,
      link: new URL(result.invite_path, window.location.origin).toString(),
    };
  } catch (err) {
    error.value = errorMessage(err);
  } finally {
    submitting.value = false;
  }
}

async function copyLink() {
  if (!created.value) return;
  try {
    await navigator.clipboard.writeText(created.value.link);
    showToast("邀请链接已复制");
  } catch {
    showToast("复制受限，请手动选择链接复制");
  }
}
</script>

<template>
  <div class="xp-public">
    <PublicHeader />
    <main class="xp-page xp-create">
      <section v-if="created" class="xp-create-done">
        <span class="xp-kicker">NEGOTIATION CREATED</span>
        <h1 class="xp-title xp-mt-16">接下来，<br />先把每个人请进来。</h1>
        <p class="xp-lede xp-mt-16">
          每位成员使用同一条公共邀请链接，但会获得各自独立的成员身份。
          创建后首先收集底线，不能跳过该环节直接宣称全组可行。
        </p>

        <div class="xp-invite xp-mt-32">
          <div class="xp-invite-copy">
            <span class="xp-label">PUBLIC INVITE / 公共邀请</span>
            <h2>把位置留给每一个人。</h2>
            <p class="xp-hint">群发给小组成员即可；成员的回答与记录彼此不可见。</p>
            <div class="xp-copy">{{ created.link }}</div>
            <div class="xp-actions">
              <button type="button" class="xp-btn xp-btn--solid" @click="copyLink">
                <AppIcon name="copy" :size="14" />复制邀请链接
              </button>
              <button type="button" class="xp-btn" @click="router.push(`/n/${created.id}`)">
                进入公共看板
              </button>
              <button type="button" class="xp-btn xp-btn--ghost" @click="router.push(`/n/${created.id}/me/bottomlines`)">
                先确认我的底线
              </button>
            </div>
          </div>
          <div class="xp-invite-qr">
            <QrCode :value="created.link" :size="176" />
            <span class="xp-label">SCAN TO JOIN</span>
            <p class="xp-hint">面对面时，让对方直接扫码加入</p>
          </div>
        </div>
      </section>

      <template v-else>
        <section class="xp-head">
          <span class="xp-kicker">LET'S MAKE ROOM FOR EVERYONE</span>
          <h1 class="xp-title xp-mt-16">发起一次，<br />舒服的共同决定。</h1>
          <p class="xp-lede xp-mt-16">先定共同条件，准备候选清单，再邀请每个人独立表达。</p>
          <div v-if="replayedFrom" class="xp-note xp-mt-16">
            <AppIcon name="history" :size="14" />
            <span>已沿用上一次协商的候选与条件，确认后即可邀请新成员。</span>
          </div>
        </section>

        <div class="xp-steps">
          <div
            v-for="(label, index) in ['共同条件', '导入候选', '检查并邀请']"
            :key="label"
            class="xp-step"
            :class="{ active: index + 1 === step, done: index + 1 < step }"
          >
            <span class="idx">0{{ index + 1 }}</span>
            <span>{{ label }}</span>
          </div>
        </div>

        <section :key="`create-step-${step}`" class="xp-panel xp-create-panel" :data-step="step">
          <template v-if="step === 1">
            <div class="xp-panel-head">
              <div>
                <span class="xp-kicker">01 / THE SHARED CONDITIONS</span>
                <h2 class="xp-mt-12">这次想一起决定什么？</h2>
                <p>公共条件只定下全组共同遵守的边界；个人底线会在加入后单独确认。</p>
              </div>
              <span class="xp-tag">FIRST CHAPTER</span>
            </div>

            <div class="xp-form">
              <div class="xp-field">
                <label for="create-title">协商名称</label>
                <input id="create-title" v-model="form.title" class="xp-input" maxlength="120" :placeholder="titlePlaceholder" />
              </div>
              <div class="xp-form-grid">
                <div class="xp-field">
                  <label for="create-name">发起者称呼</label>
                  <input id="create-name" v-model="form.initiatorName" class="xp-input" maxlength="32" placeholder="大家熟悉的称呼" />
                </div>
                <div class="xp-field">
                  <label for="create-members">小组成员人数</label>
                  <input id="create-members" v-model.number="form.memberCount" class="xp-input" type="number" :min="MIN_MEMBERS" :max="MAX_MEMBERS" step="1" />
                  <span class="xp-hint">3–15 人；低于 3 人或超过 15 人无法创建。</span>
                </div>
                <div class="xp-field">
                  <label for="create-budget">总预算 / 元</label>
                  <input id="create-budget" v-model="form.budget" class="xp-input" type="number" min="0" max="100000" step="0.01" placeholder="按本次总花费填写" />
                  <span class="xp-hint">全组总预算，不是人均预算。</span>
                </div>
                <div class="xp-field">
                  <label for="create-count">目标选择数量</label>
                  <input id="create-count" v-model.number="form.count" class="xp-input" type="number" min="1" max="8" />
                  <span class="xp-hint">最终组合需要正好选中这么多项。</span>
                </div>
                <div class="xp-field">
                  <label for="create-rounds">轮数上限</label>
                  <input id="create-rounds" v-model.number="form.rounds" class="xp-input" type="number" min="1" max="20" />
                  <span class="xp-hint">建议 4 轮。达到上限不等于全员同意。</span>
                </div>
              </div>
            </div>
          </template>

          <template v-else-if="step === 2">
            <div class="xp-panel-head">
              <div>
                <span class="xp-kicker">02 / THE CANDIDATE INDEX</span>
                <h2 class="xp-mt-12">准备候选清单。</h2>
                <p>场景速填一键开始，或导入 CSV / TSV / JSON；价格按每项总费用填写，分类可自定义。</p>
              </div>
              <span class="xp-tag">{{ rows.length }} / 30</span>
            </div>

            <div class="xp-plate">
              <div class="xp-plate-head">
                <span class="xp-label">SCENARIO PRESETS · 一个机制，多种场景</span>
                <span class="xp-tag xp-tag--peach">示例数据</span>
              </div>
              <div class="xp-plate-actions">
                <button
                  v-for="preset in presets"
                  :key="preset.key"
                  type="button"
                  class="xp-btn"
                  @click="fillScenario(preset)"
                >
                  {{ preset.emoji }} 填入{{ preset.label }}示例（{{ preset.rows.length }} 项）
                </button>
              </div>
            </div>

            <div class="xp-plate xp-mt-16">
              <div v-if="activeScenarioKey === 'dining'" class="xp-field">
                <label for="create-ocr">截图识别凭证（已有成员身份可留空）</label>
                <input id="create-ocr" v-model="ocrCredential" class="xp-input" type="password" autocomplete="off" placeholder="组织者提供的识别凭证" />
              </div>
              <div class="xp-actions xp-mt-16">
                <button type="button" class="xp-btn xp-btn--solid" :disabled="importing" @click="fileInput?.click()">
                  <AppIcon name="share" :size="14" />{{ importing ? "读取中…" : "选择 CSV / JSON 文件" }}
                </button>
                <button v-if="activeScenarioKey === 'dining'" type="button" class="xp-btn" :disabled="ocrBusy" @click="ocrInput?.click()">
                  <AppIcon name="camera" :size="14" />{{ ocrBusy ? "识别中…" : "菜单截图识别" }}
                </button>
                <button type="button" class="xp-btn" @click="showPaste = !showPaste">
                  <AppIcon name="copy" :size="14" />{{ showPaste ? "收起粘贴" : "粘贴候选文本" }}
                </button>
                <button type="button" class="xp-btn xp-btn--ghost" @click="downloadTemplate">
                  <AppIcon name="arrow" :size="13" />下载空模板
                </button>
                <input ref="fileInput" class="xp-file-input" type="file" accept=".csv,.tsv,.txt,.json,text/csv,application/json" @change="onFileChange" />
                <input v-if="activeScenarioKey === 'dining'" ref="ocrInput" class="xp-file-input" type="file" accept="image/jpeg,image/png,image/webp" @change="onOcrChange" />
              </div>

              <div v-if="showPaste" class="xp-mt-16">
                <textarea v-model="importText" class="xp-textarea" rows="6" placeholder="名称,价格,分类&#10;示例格式；从 Excel 复制后直接粘贴即可"></textarea>
                <div class="xp-between xp-mt-12 xp-wrap">
                  <span class="xp-hint">支持逗号、Tab 或分号分隔，也支持 JSON 数组。</span>
                  <button type="button" class="xp-btn xp-btn--solid" @click="importPasted">解析并导入</button>
                </div>
              </div>

              <p class="xp-hint xp-mt-16">
                聚餐场景可上传外卖/团购/店内菜单截图，由视觉模型识别成候选；任意场景都支持 CSV / JSON / 粘贴文本。
                价格单位为元，也支持 cost_cents（分）。属性列可选，格式如「辣=含;素食=未知」；未填写的属性一律按未知保留。
              </p>
              <p v-if="ocrModel" class="xp-hint">识别模型：{{ ocrModel }}</p>
              <div v-if="importError" class="xp-error xp-mt-12" role="alert">{{ importError }}</div>
              <div v-if="importNotice" class="xp-note xp-mt-12">
                <AppIcon name="check" :size="14" /><span>{{ importNotice }}</span>
              </div>
            </div>

            <div class="xp-plate xp-mt-16">
              <div class="xp-plate-head">
                <span class="xp-label">SAVED TEMPLATES · 下次可直接载入</span>
                <button v-if="templates.length" type="button" class="xp-btn xp-btn--ghost" @click="showTemplates = !showTemplates">
                  {{ showTemplates ? "收起" : `我的模板（${templates.length}）` }}
                </button>
              </div>
              <div class="xp-template-save">
                <input v-model="templateName" class="xp-input" maxlength="40" placeholder="模板名称，例如「聚餐 · 川菜馆」或「出游 · 近郊线」" />
                <button type="button" class="xp-btn" :disabled="!rows.length" @click="saveCurrentTemplate">保存当前候选</button>
              </div>
              <div v-if="showTemplates && templates.length" class="xp-template-list">
                <div v-for="template in templates" :key="template.id" class="xp-template-item">
                  <div>
                    <strong>{{ template.name }}</strong>
                    <span class="xp-hint"> · {{ template.rows.length }} 项</span>
                  </div>
                  <div class="xp-actions">
                    <button type="button" class="xp-btn xp-btn--ghost" @click="loadTemplate(template)">载入</button>
                    <button type="button" class="xp-btn xp-btn--ghost" :aria-label="`删除模板${template.name}`" @click="deleteTemplate(template)">删除</button>
                  </div>
                </div>
              </div>
            </div>

            <div v-if="rows.length" class="xp-editor xp-mt-24">
              <div class="xp-between xp-wrap">
                <span class="xp-label">CANDIDATE INDEX · 可逐项修改</span>
                <span class="xp-label">本次协商要求 13–30 项</span>
              </div>
              <div class="xp-editor-head">
                <span>候选名称</span><span>价格 / 元</span><span>分类</span><span></span>
              </div>
              <div v-for="(row, index) in rows" :key="row.key" class="xp-editor-item">
                <div class="xp-editor-row">
                  <input v-model="row.name" class="xp-input" maxlength="120" :aria-label="`第${index + 1}个候选名称`" />
                  <input v-model="row.cost" class="xp-input" type="number" min="0" step="0.01" :aria-label="`第${index + 1}个候选价格`" />
                  <input v-model="row.category" class="xp-input" list="category-options" maxlength="64" placeholder="可留空" :aria-label="`第${index + 1}个候选分类`" />
                  <button type="button" class="xp-btn xp-btn--ghost xp-editor-remove" :aria-label="`删除第${index + 1}个候选`" @click="removeRow(row.key)">
                    <AppIcon name="close" :size="14" />
                  </button>
                </div>
                <div class="xp-attr-row xp-editor-attr">
                  <button type="button" class="xp-attr-toggle" :aria-label="`为${row.name || '该候选'}录入三态属性`" @click="toggleAttrEditor(row.key)">
                    <AppIcon name="plus" :size="10" />属性
                  </button>
                  <span
                    v-for="(attr, attrIndex) in row.attributes"
                    :key="attr.key"
                    class="xp-attr xp-attr--dark editable"
                    :class="attr.state"
                    title="点击切换：含 → 不含 → 未知"
                    @click="cycleAttribute(row, attrIndex)"
                  >
                    <b>{{ attr.key }}</b>
                    <i>{{ ATTR_STATE_LABEL[attr.state] }}</i>
                    <button type="button" class="xp-attr-x" :aria-label="`删除属性 ${attr.key}`" @click.stop="removeAttribute(row, attrIndex)">×</button>
                  </span>
                  <span v-if="!row.attributes.length" class="xp-hint">未标注 · 按未知处理</span>
                </div>
                <div v-if="openAttrRow === row.key" class="xp-attr-editor">
                  <input v-model="attrKeyInput" class="xp-input" maxlength="64" placeholder="属性名，例如 辣 / 素食 / 含花生" :aria-label="`为${row.name || '该候选'}填写属性名`" @keyup.enter="addAttribute(row)" />
                  <select v-model="attrStateInput" class="xp-select" :aria-label="`为${row.name || '该候选'}选择属性状态`">
                    <option v-for="state in ATTR_STATES" :key="state" :value="state">{{ ATTR_OPTION_LABEL[state] }}</option>
                  </select>
                  <button type="button" class="xp-btn" @click="addAttribute(row)">添加</button>
                  <span class="xp-hint">未标注不等于不含，会按未知保留，等待事实确认。</span>
                </div>
              </div>
              <datalist id="category-options">
                <option v-for="category in categories" :key="category" :value="category" />
              </datalist>
            </div>

            <div v-else class="xp-empty">
              <div class="xp-empty-icon"><AppIcon name="ticket" :size="22" /></div>
              <h3>还没有候选</h3>
              <p>用场景示例快速开始、导入清单，或手动添加。应用不会预置任何候选项。</p>
            </div>

            <div v-if="overLimit" class="xp-plate xp-mt-16">
              <div class="xp-between">
                <strong class="xp-strong">裁剪助手</strong>
                <span class="xp-tag xp-tag--peach">{{ rows.length }} 项 · 上限 {{ MAX_CANDIDATES }}</span>
              </div>
              <p class="xp-hint xp-mt-8">导入的清单常常超过 30 项。选择保留策略，一次收敛到可协商的规模，之后仍可手动增删。</p>
              <div class="xp-trim-chips">
                <span v-for="[name, count] in categoryCounts" :key="name" class="xp-tag">{{ name }} {{ count }}</span>
              </div>
              <div class="xp-actions xp-mt-12">
                <label class="xp-trim-target">保留 <input v-model.number="trimTarget" class="xp-input" type="number" min="13" max="30" /> 项</label>
                <button type="button" class="xp-btn" @click="applyTrim('even')">按分类等比保留</button>
                <button type="button" class="xp-btn" @click="applyTrim('price')">按价格从低到高保留</button>
              </div>
            </div>

            <button type="button" class="xp-btn xp-btn--ghost xp-mt-16" :disabled="rows.length >= MAX_CANDIDATES" @click="addRow">
              <AppIcon name="plus" :size="14" />手动添加一行
            </button>
          </template>

          <template v-else>
            <div class="xp-panel-head">
              <div>
                <span class="xp-kicker">03 / THE INVITATION</span>
                <h2 class="xp-mt-12">再看一眼，就可以邀请大家了。</h2>
                <p>创建后先邀请成员独立确认底线。只有每个人明确接受同一版本，结果才会标记为全员同意。</p>
              </div>
              <span class="xp-tag xp-tag--mint">READY</span>
            </div>
            <div class="xp-review">
              <div class="xp-review-row"><span>协商名称</span><strong>{{ form.title }}</strong></div>
              <div class="xp-review-row"><span>发起者 / 小组成员人数</span><strong>{{ form.initiatorName }} / {{ form.memberCount }} 人</strong></div>
              <div class="xp-review-row"><span>预算 / 目标数量</span><strong>总计 ¥{{ form.budget }} / {{ form.count }} 项</strong></div>
              <div class="xp-review-row"><span>候选数量 / 轮数上限</span><strong>{{ rows.length }} 个 / {{ form.rounds }} 轮</strong></div>
              <div class="xp-review-row"><span>候选分类</span><strong>{{ categories.length ? categories.join("、") : "未分类" }}</strong></div>
              <div class="xp-review-row">
                <span>属性标注</span>
                <strong>
                  {{ attributeCoverage().marked }} / {{ attributeCoverage().total }} 个候选已标注
                  <template v-if="attributeCoverage().marked < attributeCoverage().total"> · 其余按未知</template>
                </strong>
              </div>
            </div>
            <div class="xp-note xp-mt-16">
              <AppIcon name="shield" :size="14" />
              <span>创建后先邀请成员独立确认底线。只有每个人明确接受同一版本，结果才会标记为全员同意。</span>
            </div>
          </template>

          <div v-if="error" class="xp-error xp-mt-16" role="alert">{{ error }}</div>

          <div class="xp-form-actions">
            <p>本页不会公开成员的个人回答。</p>
            <div class="xp-actions">
              <button type="button" class="xp-btn xp-btn--ghost" @click="back">{{ step === 1 ? "取消" : "上一步" }}</button>
              <button type="button" class="xp-btn xp-btn--solid" :disabled="submitting" @click="next">
                {{ submitting ? "正在创建…" : step === 3 ? "创建并邀请" : "下一步" }}
                <AppIcon name="arrow" :size="15" />
              </button>
            </div>
          </div>
        </section>
      </template>
    </main>
  </div>
</template>