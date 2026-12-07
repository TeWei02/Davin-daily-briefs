/* Davin Daily Briefs — 共用資料層與視覺工具
 * 只依賴瀏覽器原生 API，無外部套件。
 * 對外提供 window.BRIEF
 */
(function (global) {
  'use strict';

  /* ---------- 來源配色（依品牌色，未知來源用穩定雜湊色） ---------- */
  var SOURCE_COLORS = {
    'Hacker News': '#FF6B35',
    'The Verge': '#8B5CF6',
    'Ars Technica': '#FF4B2B',
    'TechCrunch': '#10B981',
    'INSIDE': '#3B82F6',
    'TechNews': '#14B8A6',
    'iThome': '#F59E0B'
  };
  var FALLBACK = ['#6366F1', '#EC4899', '#0EA5E9', '#F97316', '#84CC16', '#A855F7'];

  function hash(str) {
    var h = 0;
    for (var i = 0; i < str.length; i++) h = (h * 31 + str.charCodeAt(i)) >>> 0;
    return h;
  }

  function colorOf(name) {
    if (!name) return FALLBACK[0];
    if (SOURCE_COLORS[name]) return SOURCE_COLORS[name];
    return FALLBACK[hash(name) % FALLBACK.length];
  }

  /* ---------- 日期工具 ---------- */
  var WEEK = ['週日', '週一', '週二', '週三', '週四', '週五', '週六'];

  function parseDate(str) {
    var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String(str || ''));
    if (!m) return null;
    return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
  }

  function weekday(str) {
    var d = parseDate(str);
    return d ? WEEK[d.getDay()] : '';
  }

  function mmdd(str) {
    return String(str || '').slice(5).replace('-', '/');
  }

  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  /* ---------- Markdown 摘要解析 ---------- */
  /* 產生的 md 結構：
   *   # 2026-12-07 技術與商業摘要
   *   > 自動彙整 · N 個來源 · 共 M 則
   *   ## 分類
   *   - [標題](url) — *來源* · HH:MM
   *     > 摘要
   */
  function parseBrief(md, date) {
    var lines = String(md || '').split(/\r?\n/);
    var sections = [];
    var current = null;
    var item = null;
    var heading = '';
    var lead = '';

    function push() {
      if (item && item.title) {
        if (!current) { current = { name: '摘要', items: [] }; sections.push(current); }
        current.items.push(item);
      }
      item = null;
    }

    for (var i = 0; i < lines.length; i++) {
      var raw = lines[i];
      var line = raw.trim();

      if (!line) continue;

      var h1 = /^#\s+(.+)$/.exec(line);
      if (h1 && !/^##/.test(line)) {
        push();
        heading = h1[1].trim();
        continue;
      }

      var h2 = /^##\s+(.+)$/.exec(line);
      if (h2) {
        push();
        current = { name: h2[1].trim(), items: [] };
        sections.push(current);
        continue;
      }

      if (/^<sub>/.test(line)) { push(); continue; }
      if (/^-{3,}$/.test(line)) { push(); continue; }

      var quote = /^>\s?(.*)$/.exec(line);
      if (quote) {
        if (item) {
          item.summary = item.summary ? item.summary + ' ' + quote[1].trim() : quote[1].trim();
        } else if (!lead) {
          lead = quote[1].trim();
        }
        continue;
      }

      var li = /^[-*]\s+(.+)$/.exec(line);
      if (li) {
        push();
        var body = li[1];
        var link = /^\[([^\]]+)\]\(([^)\s]+)\)/.exec(body);
        var rest = link ? body.slice(link[0].length) : body;

        var src = /\*\*?([^*]+)\*\*?/.exec(rest);
        var time = /(\d{1,2}:\d{2})/.exec(rest);

        item = {
          title: link ? link[1].trim() : body.replace(/\s*[—–-]\s*\*[^*]+\*.*$/, '').trim(),
          url: link ? link[2] : '',
          source: src ? src[1].trim() : '',
          time: time ? time[1] : '',
          summary: ''
        };
        continue;
      }
      push();
    }
    push();

    sections = sections.filter(function (s) { return s.items.length; });

    var flat = [];
    sections.forEach(function (s) {
      s.items.forEach(function (it) {
        it.section = s.name;
        flat.push(it);
      });
    });

    var counts = {};
    flat.forEach(function (it) {
      var k = it.source || '其他';
      counts[k] = (counts[k] || 0) + 1;
    });

    var sources = Object.keys(counts).map(function (k) {
      return { name: k, count: counts[k], color: colorOf(k) };
    }).sort(function (a, b) { return b.count - a.count; });

    return {
      date: date || '',
      heading: heading,
      lead: lead,
      sections: sections,
      items: flat,
      total: flat.length,
      sources: sources,
      sourceCount: sources.length
    };
  }

  /* ---------- 取檔 ---------- */
  function pathOf(date) {
    return date.slice(0, 4) + '/' + date.slice(5, 7) + '/' + date + '.md';
  }

  function getJSON(url) {
    return fetch(url, { cache: 'no-store' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.json();
    });
  }

  function getBrief(date) {
    return fetch(pathOf(date), { cache: 'no-cache' }).then(function (r) {
      if (!r.ok) throw new Error('HTTP ' + r.status);
      return r.text();
    }).then(function (md) {
      return parseBrief(md, date);
    });
  }

  /* ---------- 小元件 ---------- */
  function badge(item) {
    var c = colorOf(item.source);
    return '<span class="src" style="--c:' + c + '">' +
      '<i class="dot"></i>' + esc(item.source || '來源') + '</span>';
  }

  function clock(t) {
    return t ? '<span class="clock">' + esc(t) + '</span>' : '';
  }

  function host(url) {
    try { return new URL(url).hostname.replace(/^www\./, ''); }
    catch (e) { return ''; }
  }

  global.BRIEF = {
    colorOf: colorOf,
    esc: esc,
    weekday: weekday,
    mmdd: mmdd,
    parseDate: parseDate,
    parseBrief: parseBrief,
    pathOf: pathOf,
    getJSON: getJSON,
    getBrief: getBrief,
    badge: badge,
    clock: clock,
    host: host
  };
})(window);
