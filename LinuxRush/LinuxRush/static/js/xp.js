// LinuxRush — система космических очков (XP)
// Очки считаются из прогресса уроков (localStorage), как на дашборде:
// 10 XP за задание, +50 XP бонусом за полностью пройденный урок, уровень = floor(xp / 100) + 1.
(function () {
    'use strict';

    var TOTAL_LESSONS = 9;
    var TASKS_PER_LESSON = 5;
    var XP_PER_TASK = 10;
    var XP_PER_LESSON = 50;
    var XP_PER_LEVEL = 100;
    var SHOWN_KEY = 'lr_achievements';

    var LEVEL_TITLES = {
        1: 'Космонавт-новичок',
        2: 'Космонавт-курсант',
        3: 'Космонавт-пилот',
        4: 'Космонавт-капитан',
        5: 'Космонавт-ас',
        8: 'Командир эскадры',
        10: 'Легенда космоса'
    };

    var MILESTONES = [
        { id: 'first_task', icon: 'fa-seedling', color: '#00ff9d', title: 'Первый шаг', desc: 'Выполнено первое задание в терминале', check: function (s) { return s.tasksCompleted >= 1; } },
        { id: 'first_lesson', icon: 'fa-rocket', color: '#ffd700', title: 'Первая миссия', desc: 'Урок пройден полностью', check: function (s) { return s.lessonsCompleted >= 1; } },
        { id: 'lvl_2', icon: 'fa-user-astronaut', color: '#00f2fe', title: 'Космонавт 2 уровня', desc: 'Набрано 100 XP', check: function (s) { return s.level >= 2; } },
        { id: 'lvl_3', icon: 'fa-helmet-safety', color: '#ff6b35', title: 'Космонавт 3 уровня', desc: 'Набрано 200 XP', check: function (s) { return s.level >= 3; } },
        { id: 'half', icon: 'fa-meteor', color: '#a78bfa', title: 'Полпути к звёздам', desc: 'Пройдено 5 уроков из 9', check: function (s) { return s.lessonsCompleted >= 5; } },
        { id: 'lvl_5', icon: 'fa-medal', color: '#f43f5e', title: 'Космонавт 5 уровня', desc: 'Набрано 400 XP', check: function (s) { return s.level >= 5; } },
        { id: 'all_lessons', icon: 'fa-trophy', color: '#ffd700', title: 'Покоритель галактики', desc: 'Все 9 уроков пройдены', check: function (s) { return s.lessonsCompleted >= 9; } },
        { id: 'lvl_8', icon: 'fa-chess-king', color: '#8b5cf6', title: 'Командир эскадры', desc: 'Набрано 700 XP', check: function (s) { return s.level >= 8; } },
        { id: 'lvl_10', icon: 'fa-crown', color: '#ffd700', title: 'Легенда космоса', desc: 'Набрано 900 XP', check: function (s) { return s.level >= 10; } }
    ];

    function lessonTasksDone(id) {
        try {
            var saved = JSON.parse(localStorage.getItem('lesson_' + id + '_progress'));
            if (!saved) return 0;
            var done = 0;
            for (var t in saved) { if (saved[t]) done++; }
            return done;
        } catch (e) {
            return 0;
        }
    }

    function compute() {
        var tasksCompleted = 0;
        var lessonsCompleted = 0;
        for (var i = 1; i <= TOTAL_LESSONS; i++) {
            var done = lessonTasksDone(i);
            tasksCompleted += done;
            if (done >= TASKS_PER_LESSON) lessonsCompleted++;
        }
        var totalXp = tasksCompleted * XP_PER_TASK + lessonsCompleted * XP_PER_LESSON;
        var level = Math.floor(totalXp / XP_PER_LEVEL) + 1;
        var xpIntoLevel = totalXp - (level - 1) * XP_PER_LEVEL;
        return {
            tasksCompleted: tasksCompleted,
            lessonsCompleted: lessonsCompleted,
            totalXp: totalXp,
            level: level,
            xpIntoLevel: xpIntoLevel,
            xpToNext: XP_PER_LEVEL - xpIntoLevel
        };
    }

    function levelTitle(level) {
        var keys = Object.keys(LEVEL_TITLES).map(Number).sort(function (a, b) { return a - b; });
        var title = LEVEL_TITLES[1];
        for (var i = 0; i < keys.length; i++) {
            if (keys[i] <= level) title = LEVEL_TITLES[keys[i]];
        }
        return title;
    }

    function getShown() {
        try { return JSON.parse(localStorage.getItem(SHOWN_KEY)) || []; } catch (e) { return []; }
    }

    function setShown(arr) {
        localStorage.setItem(SHOWN_KEY, JSON.stringify(arr));
    }

    // Серверный прогресс (рендерится в атрибуте data-server-xp).
    // Используется как запасной вариант, когда в localStorage ничего нет
    // (например, после входа с другого устройства).
    function serverFallback() {
        var el = document.querySelector('.xp-widget[data-server-xp]');
        if (!el) return null;
        var xp = parseInt(el.getAttribute('data-server-xp'), 10);
        if (!isFinite(xp) || xp <= 0) return null;
        var level = Math.floor(xp / XP_PER_LEVEL) + 1;
        var xpIntoLevel = xp - (level - 1) * XP_PER_LEVEL;
        return {
            tasksCompleted: 0,
            lessonsCompleted: 0,
            totalXp: xp,
            level: level,
            xpIntoLevel: xpIntoLevel,
            xpToNext: XP_PER_LEVEL - xpIntoLevel
        };
    }

    function renderWidget() {
        var s = compute();
        if (s.totalXp === 0) {
            var fallback = serverFallback();
            if (fallback) s = fallback;
        }
        var setText = function (id, v) {
            var el = document.getElementById(id);
            if (el) el.textContent = v;
        };
        setText('xp-level', s.level);
        setText('xp-total', s.totalXp);
        setText('xp-next', 'До уровня ' + (s.level + 1) + ': ' + s.xpToNext + ' XP');
        var fill = document.getElementById('xp-bar-fill');
        if (fill) fill.style.width = (s.xpIntoLevel / XP_PER_LEVEL * 100) + '%';
        var title = document.getElementById('xp-title');
        if (title) title.textContent = levelTitle(s.level);
        return s;
    }

    function showConfetti() {
        var layer = document.querySelector('.lr-confetti-layer');
        if (!layer) {
            layer = document.createElement('div');
            layer.className = 'lr-confetti-layer';
            document.body.appendChild(layer);
        }
        var colors = ['#ffd700', '#00f2fe', '#ff6b35', '#a78bfa', '#00ff9d', '#f43f5e', '#ffffff'];
        for (var i = 0; i < 26; i++) {
            var piece = document.createElement('span');
            piece.className = 'lr-confetti';
            piece.style.left = (Math.random() * 100) + 'vw';
            piece.style.background = colors[Math.floor(Math.random() * colors.length)];
            piece.style.animationDuration = (1.6 + Math.random() * 1.4) + 's';
            piece.style.animationDelay = (Math.random() * 0.6) + 's';
            layer.appendChild(piece);
        }
        setTimeout(function () {
            if (layer.parentNode) layer.parentNode.removeChild(layer);
        }, 3600);
    }

    function showPopup(m) {
        var el = document.createElement('div');
        el.className = 'lr-achievement';
        el.innerHTML =
            '<div class="lr-ach-icon" style="background:' + m.color + ';">' +
            '<i class="fas ' + m.icon + '"></i></div>' +
            '<div class="lr-ach-text">' +
            '<p class="lr-ach-label">Достижение получено</p>' +
            '<h4 class="lr-ach-title">' + m.title + '</h4>' +
            '<p class="lr-ach-desc">' + m.desc + '</p>' +
            '</div>';
        document.body.appendChild(el);
        showConfetti();
        setTimeout(function () {
            el.classList.add('hide');
            setTimeout(function () {
                if (el.parentNode) el.parentNode.removeChild(el);
            }, 420);
        }, 4200);
    }

    function checkMilestones(s, showPopups) {
        var shown = getShown();
        var fresh = [];
        for (var i = 0; i < MILESTONES.length; i++) {
            var m = MILESTONES[i];
            if (shown.indexOf(m.id) === -1 && m.check(s)) fresh.push(m);
        }
        if (fresh.length) {
            var updated = shown.concat(fresh.map(function (f) { return f.id; }));
            setShown(updated);
            if (showPopups) {
                fresh.forEach(function (m, idx) {
                    setTimeout(function () { showPopup(m); }, idx * 1400);
                });
            }
        }
    }

    function showXpGain(amount) {
        var el = document.createElement('div');
        el.className = 'lr-xp-float';
        el.textContent = '+' + amount + ' XP';
        document.body.appendChild(el);
        setTimeout(function () {
            if (el.parentNode) el.parentNode.removeChild(el);
        }, 1700);
    }

    function init() {
        var s = renderWidget();
        checkMilestones(s, false);
        return s;
    }

    function onProgressChange() {
        var s = renderWidget();
        var widget = document.querySelector('.xp-widget');
        if (widget) {
            widget.classList.remove('glow');
            void widget.offsetWidth;
            widget.classList.add('glow');
        }
        checkMilestones(s, true);
        return s;
    }

    window.XpSystem = {
        init: init,
        compute: compute,
        renderWidget: renderWidget,
        onProgressChange: onProgressChange,
        showXpGain: showXpGain,
        levelTitle: levelTitle
    };
})();
