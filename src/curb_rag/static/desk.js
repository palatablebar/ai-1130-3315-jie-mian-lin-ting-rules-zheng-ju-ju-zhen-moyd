async function fetchRecord(path, body) {
  const request = body === undefined ? {} : {
    method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body)
  };
  const response = await fetch(path, request);
  const document = await response.json();
  if (!response.ok) throw new Error(`服务返回 ${response.status}`);
  return document;
}

function cell(tag, content, style) {
  const element = document.createElement(tag);
  if (style) element.className = style;
  element.textContent = content;
  return element;
}

function caption(parent, title, detail) {
  const row = cell('div', '', 'metric');
  row.append(cell('dt', title), cell('dd', detail));
  parent.append(row);
}

function replace(target, parts) {
  document.querySelector(target).replaceChildren(...parts);
}

const localized = {
  SWITCH_INDEX_ALIAS:'批准切换', HOLD_INDEX_ALIAS:'暂停切换',
  ALLOCATE_TEST_FIRINGS:'下达试烧单', DEFER_NO_COMPATIBLE_KILN:'留待排窑',
  SIGN_PLANT_CATALOG:'同意上线', RETURN_CATALOG_FOR_REVIEW:'退回复核',
  ISSUE_TRAINING_SEATS:'发放培训席位', HOLD_TRAINING_SEATS:'暂缓培训席位',
  ISSUE_TIME_GRID:'已证实规则', PENDING_STREET_AUTHORITY:'待路政核实', ASK_LOCATION_OR_TIME:'待补位置或时段',
  INSUFFICIENT_CONTINUOUS_WINDOW:'连续时段不足',
  PROTECTED_LOT_LOST:'受保护拍品缺失', ROLLBACK_NOT_READY:'回退代际未设置',
  RESTRICTED_ITEM_EXPOSED:'首屏出现禁售苗', REGION_GAIN_MISSED:'地区指标未达标',
  CALIBRATION_UNRELIABLE:'校准误差超标', NO_SUPPORTED_DEVICE:'样本支持不足'
};

async function renderScenario(form, evaluate) {
  const mark = document.querySelector('#state');
  const submit = form.querySelector('button[type="submit"]');
  submit.disabled = true;
  form.setAttribute('aria-busy','true');
  try {
    const name = new FormData(form).get('scenario');
    const source = await fetchRecord(`/api/scenarios/${name}`);
    const result = await fetchRecord('/api/run', source.values);
    evaluate(result);
    mark.textContent = localized[result.result.decision] ?? result.result.decision;
    mark.dataset.decision = result.result.decision;
  } catch (error) {
    mark.textContent = `暂时无法运行。${error.message}`;
    delete mark.dataset.decision;
  } finally {
    submit.disabled = false;
    form.removeAttribute('aria-busy');
  }
}

function bind(evaluate) {
  const form = document.querySelector('form');
  form.addEventListener('submit', event => {
    event.preventDefault();
    renderScenario(form, evaluate);
  });
  renderScenario(form, evaluate);
}

const states = {allow:'允许',deny:'禁止',unknown:'待核实',conflict:'公告冲突',restricted:'受限'};
const clock = point => `${String(Math.floor(point/60)).padStart(2,'0')}:${String(point%60).padStart(2,'0')}`;

function selectRule(button, entry) {
  for (const toggle of document.querySelectorAll('#cells button')) {
    toggle.setAttribute('aria-pressed',String(toggle === button));
  }
  replace('#quotes',entry?.evidence.length ? entry.evidence.map(rule => cell('li',`${rule.id} · ${rule.text}`)) : [cell('li','该时段没有可公开引用的证据')]);
}

bind(receipt => {
  const matrix = receipt.result;
  const stats = document.querySelector('#metrics');
  stats.replaceChildren();
  caption(stats,'路段',matrix.road ?? '待确认');
  caption(stats,'已证实分钟',matrix.resolved_minutes);
  caption(stats,'未决格',(matrix.states.conflict ?? 0)+(matrix.states.unknown ?? 0));
  caption(stats,'按授权裁剪',matrix.restricted);
  const rows = matrix.matrix.map((entry,index) => {
    const lane = cell('tr','');
    const state = cell('td',states[entry.state]);
    state.dataset.cell = entry.state;
    const source = cell('td','');
    const button = cell('button',entry.evidence.length || '无');
    button.type='button';
    button.title=`查看 ${clock(entry.from)} 至 ${clock(entry.to)} 的证据`;
    button.addEventListener('click',() => selectRule(button,entry));
    source.append(button);
    lane.append(cell('td',String(index+1)),cell('td',clock(entry.from)),cell('td',clock(entry.to)),state,source);
    return lane;
  });
  replace('#cells',rows);
  selectRule(rows[0]?.querySelector('button'),matrix.matrix[0]);
  document.querySelector('#receipt').textContent=`查证回执 ${receipt.receipt_sha256.slice(0,16)}`;
});
