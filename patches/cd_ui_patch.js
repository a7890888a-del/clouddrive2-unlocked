// CloudDrive2 UI patch v2 — 会员页显示与后端能力对齐
(function () {
    'use strict';

    // ── 本地调试：URL hash 里带 #cdtoken=xxx 时自动写入 localStorage ──
    (function () {
        try {
            var h = location.hash || '';
            var m = h.match(/cdtoken=([0-9a-fA-F\-]{20,})/);
            if (m) {
                localStorage.setItem('cd_token', m[1]);
                history.replaceState(null, '', location.pathname + location.search);
                location.reload();
                return;
            }
        } catch (e) {}
    })();

    var GREEN = '#22c55e';
    var GREEN_BG = 'rgba(34,197,94,0.12)';
    var GREEN_BORDER = 'rgba(34,197,94,0.45)';

    // ── 精确文本替换 ────────────────────────────────────────
    var TEXT_RULES = [
        [/^Basic$/i, '永久 Pro'],
        [/^Basic\s*基础会员$/, '永久 Pro'],
        [/^基础会员$/, '永久 Pro'],
        [/^¥\s*0\.00$/, '¥ 99,999,999.00'],
        [/^¥\s*0$/, '¥ 99,999,999.00'],
        [/^账户余额[:：]\s*¥\s*0\.00$/, '账户余额: ¥ 99,999,999.00'],
        [/^App\s*Pro[:：]\s*已禁用$/, 'App Pro: 已启用'],
        [/^已禁用$/, '已启用'],
        [/^未启用$/, '已启用'],
        // 激活码文案修正（含二次覆盖兜底）
        [/^永久\s*Pro\s*已解锁[，,]\s*需激活码$/, '永久 Pro 已解锁，无需激活码'],
        [/^永久Pro已解锁[，,]\s*需激活码$/, '永久 Pro 已解锁，无需激活码'],
        [/^输入你的激活码以解锁高级功能$/, '永久 Pro 已解锁，无需激活码'],
        [/^输入激活码$/, '已永久激活'],
        [/^检查激活码$/, '已激活']
    ];

    // ── 数字卡片 ────────────────────────────────────────────
    var CARD_RULES = [
        { title: /最大云账户数/, value: '不限' },
        { title: /最大挂载点数/, value: '不限' },
        { title: /备份任务数/, value: '不限' }
    ];

    // ── 图标替换：✕ × ✖ → ✓ ─────────────────────────────────
    var ICON_CHARS = { '\u2715': '\u2713', '\u2716': '\u2713', '\u2717': '\u2713',
                       '\u2718': '\u2713', '\u00D7': '\u2713', '✕': '✓', '×': '✓', '✖': '✓' };

    function replaceIconChars(str) {
        var out = str, changed = false;
        for (var k in ICON_CHARS) {
            if (out.indexOf(k) >= 0) {
                out = out.split(k).join(ICON_CHARS[k]);
                changed = true;
            }
        }
        return changed ? out : null;
    }

    function tryReplaceText(node) {
        var t = node.nodeValue;
        if (!t) return false;
        var trimmed = t.trim();
        if (!trimmed) return false;

        // 1) 图标字符替换（很短，含 ✕ × 之类）
        if (trimmed.length <= 4) {
            var iconOut = replaceIconChars(trimmed);
            if (iconOut !== null) {
                var lead0 = t.match(/^\s*/)[0], tail0 = t.match(/\s*$/)[0];
                node.nodeValue = lead0 + iconOut + tail0;
                return true;
            }
        }

        if (trimmed.length > 90) return false;

        // 2) 文本规则
        var out = trimmed, changed = false;
        for (var i = 0; i < TEXT_RULES.length; i++) {
            if (TEXT_RULES[i][0].test(out)) {
                out = out.replace(TEXT_RULES[i][0], TEXT_RULES[i][1]);
                changed = true;
                break;
            }
        }
        // 3) 文案里残留的 "需激活码" 兜底
        if (!changed && out.indexOf('需激活码') >= 0 && out.indexOf('无需激活码') < 0) {
            out = out.replace(/需激活码/g, '无需激活码');
            changed = true;
        }

        if (changed && out !== trimmed) {
            var lead = t.match(/^\s*/)[0], tail = t.match(/\s*$/)[0];
            node.nodeValue = lead + out + tail;
            return true;
        }
        return false;
    }

    function walkTextNodes(root, fn) {
        var walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null, false);
        var n, list = [];
        while ((n = walker.nextNode())) list.push(n);
        for (var i = 0; i < list.length; i++) fn(list[i]);
    }

    // ── 数字卡片 ────────────────────────────────────────────
    function patchCards() {
        var all = document.querySelectorAll('div,span,p,section,article,li');
        for (var i = 0; i < all.length; i++) {
            var el = all[i];
            if (el.childElementCount > 6) continue;
            var txt = (el.textContent || '').trim();
            for (var k = 0; k < CARD_RULES.length; k++) {
                var rule = CARD_RULES[k];
                if (!rule.title.test(txt) || txt.length > 60) continue;
                walkTextNodes(el, function (node) {
                    var v = (node.nodeValue || '').trim();
                    if (/^\d+$/.test(v) && v !== rule.value) {
                        var lead = node.nodeValue.match(/^\s*/)[0];
                        var tail = node.nodeValue.match(/\s*$/)[0];
                        node.nodeValue = lead + rule.value + tail;
                    }
                });
            }
        }
    }

    // ── 图标元素：fa-times / fa-xmark → fa-check，并染绿 ──────
    function patchIconElements() {
        var icons = document.querySelectorAll('i, span, svg');
        for (var i = 0; i < icons.length; i++) {
            var el = icons[i];
            var cls = el.className;
            if (typeof cls !== 'string') cls = (cls && cls.baseVal) || '';
            if (!/fa-(times|xmark|circle-xmark|ban)/.test(cls)) continue;

            var newCls = cls.replace(/fa-(times|xmark|circle-xmark|ban)/g, 'fa-check');
            el.className = newCls;
            el.style.color = GREEN;
        }
    }

    // ── 含"已启用"的徽章/按钮：强制绿色 ─────────────────────
    function patchEnabledBadges() {
        var nodes = document.querySelectorAll('span,div,button,label,p,li,td');
        for (var i = 0; i < nodes.length; i++) {
            var el = nodes[i];
            if (el.childElementCount > 2) continue;
            var txt = (el.textContent || '').trim();
            if (!/已启用$/.test(txt)) continue;
            if (txt.length > 12) continue;

            // 只染有红字/红底特征的元素
            var cs = window.getComputedStyle(el);
            var isRed = /rgb\(2[0-9]{2},\s*(?:6[0-9]|[0-9]{1,2}),\s*(?:6[0-9]|[0-9]{1,2})\)/.test(cs.color) ||
                        /rgb\(2[0-9]{2},\s*(?:6[0-9]|[0-9]{1,2}),\s*(?:6[0-9]|[0-9]{1,2})\)/.test(cs.backgroundColor);

            if (isRed || txt.indexOf('\u2713') < 0) {
                el.style.color = GREEN;
                el.style.borderColor = GREEN_BORDER;
                el.style.backgroundColor = GREEN_BG;
                if (el.parentElement) {
                    var pcs = window.getComputedStyle(el.parentElement);
                    if (/rgb\(2[0-9]{2},\s*(?:6[0-9]|[0-9]{1,2}),\s*(?:6[0-9]|[0-9]{1,2})\)/.test(pcs.color)) {
                        el.parentElement.style.color = GREEN;
                    }
                }
            }
        }
    }

    function applyAll() {
        try { walkTextNodes(document.body, tryReplaceText); } catch (e) {}
        try { patchIconElements(); } catch (e) {}
        try { patchCards(); } catch (e) {}
        try { patchEnabledBadges(); } catch (e) {}
    }

    var scheduled = false;
    function schedule() {
        if (scheduled) return;
        scheduled = true;
        requestAnimationFrame(function () {
            scheduled = false;
            applyAll();
        });
    }

    var obs = new MutationObserver(schedule);
    obs.observe(document.documentElement, { childList: true, subtree: true, characterData: true });

    function boot() {
        applyAll();
        setTimeout(applyAll, 600);
        setTimeout(applyAll, 1800);
        setTimeout(applyAll, 4000);
        setInterval(applyAll, 2500);
    }

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', boot);
    } else {
        boot();
    }

    window.__cdPatchApply = applyAll;
})();
