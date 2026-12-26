/* ─────────────────────────────────────────────────
   RENBALL CHART.JS GLOBAL DEFAULTS
   Include this AFTER Chart.js loads.
   ───────────────────────────────────────────────── */

(function () {
  if (typeof Chart === 'undefined') {
    console.warn('Chart.js not loaded — load it before chart-defaults.js');
    return;
  }

  // Pull tokens directly from CSS so they stay in sync with design-tokens.css
  const css = getComputedStyle(document.documentElement);
  const C = {
    text: css.getPropertyValue('--text').trim() || '#e8efe8',
    textSecondary: css.getPropertyValue('--text-secondary').trim() || '#8fa68f',
    textMuted: css.getPropertyValue('--text-muted').trim() || '#5a735a',
    border: css.getPropertyValue('--border').trim() || '#1e2e1e',
    borderLight: css.getPropertyValue('--border-light').trim() || '#2d3d2d',
    accent: css.getPropertyValue('--accent').trim() || '#c1ff72',
    accentDim: css.getPropertyValue('--accent-dim').trim() || '#8fbf45',
    bgCard: css.getPropertyValue('--bg-card').trim() || '#111a11',
    serif: css.getPropertyValue('--serif').trim() || "'Instrument Serif', Georgia, serif",
    sans: css.getPropertyValue('--sans').trim() || "'DM Sans', sans-serif",
    mono: css.getPropertyValue('--mono').trim() || "'JetBrains Mono', monospace",
  };

  // Renball palette for charts with multiple series
  window.RENBALL_COLORS = {
    primary: C.accent,
    primaryDim: C.accentDim,
    secondary: '#72c1ff',
    secondaryDim: '#458fbf',
    tertiary: '#ff72c1',
    quaternary: '#ffc172',
    neutral: C.textSecondary,
    palette: ['#c1ff72', '#72c1ff', '#ff72c1', '#ffc172', '#a472ff', '#72ffd4'],
    tokens: C,
  };

  // Shared helpers for chart configs
  window.RENBALL_HELPERS = {
    /**
     * Compute a tight "nice" axis range from data values.
     *
     * Snaps to multiples of `step` and pads beyond the data extent by
     * `padding`. Useful for football percentages where forcing a 0–100
     * scale crushes 60–85% variation flat.
     *
     * Usage:
     *   y: {
     *     ...RENBALL_HELPERS.niceRange(values),
     *     title: { display: true, text: 'Conversion rate (%)' }
     *   }
     *
     * Options:
     *   padding     — pp of headroom above max / below min (default 4)
     *   step        — round to this multiple (default 5)
     *   includeZero — extend lower bound to 0 if data is positive (default false)
     *   floor / ceil — hard clamps (defaults 0 and 100 for percentages)
     */
    niceRange(values, opts) {
      opts = opts || {};
      const padding = opts.padding != null ? opts.padding : 4;
      const step    = opts.step    != null ? opts.step    : 5;
      const includeZero = !!opts.includeZero;
      const floor = opts.floor != null ? opts.floor :   0;
      const ceil  = opts.ceil  != null ? opts.ceil  : 100;

      const clean = (values || []).filter(v => typeof v === 'number' && !isNaN(v));
      if (!clean.length) return { min: floor, max: ceil };

      const dataMin = Math.min(...clean);
      const dataMax = Math.max(...clean);
      let lo = Math.floor((dataMin - padding) / step) * step;
      let hi = Math.ceil ((dataMax + padding) / step) * step;
      if (includeZero) lo = Math.min(lo, 0);
      lo = Math.max(lo, floor);
      hi = Math.min(hi, ceil);
      if (hi - lo < step) hi = lo + step;
      return { min: lo, max: hi };
    },
  };

  // ── Global Chart.js defaults ───────────────────────────
  Chart.defaults.color = C.textSecondary;
  Chart.defaults.borderColor = C.border;
  Chart.defaults.font.family = C.sans;
  Chart.defaults.font.size = 13;
  // Axis ticks and tooltips format numbers with this locale; pinned so a
  // German/Swiss browser doesn't print 3,857 as "3.857" (CLAUDE.md §4.4).
  Chart.defaults.locale = 'en-GB';

  // Wider-and-shorter charts so the full plot fits on a laptop viewport.
  // aspectRatio = width / height. At a ~980px chart-wrap width, 3.0 → ~325px height.
  // On a phone (~340px chart width) 3.0 would leave ~110px, so narrow screens get 1.1.
  Chart.defaults.responsive = true;
  Chart.defaults.maintainAspectRatio = true;
  Chart.defaults.aspectRatio = window.matchMedia('(max-width: 600px)').matches ? 1.1 : 3;

  function wrapLine(text, max) {
    const lines = [];
    let line = '';
    text.split(' ').forEach((word) => {
      if (line.trim() && (line + ' ' + word).length > max) { lines.push(line); line = word; }
      else line = line ? line + ' ' + word : word;
    });
    return lines.concat(line);
  }

  // Touch screens: a finger can't hit a 5px interval line, so a tap picks the nearest
  // row or column. Scatter plots keep the nearest point. Mouse behaviour is unchanged.
  if (window.matchMedia('(pointer: coarse)').matches) {
    Chart.register({
      id: 'renballTouch',
      beforeInit(chart) {
        const scatter = chart.config.type === 'scatter';
        chart.options.interaction = {
          mode: 'nearest', intersect: false,
          axis: scatter ? 'xy' : (chart.options.indexAxis || 'x'),
        };
        // On a phone the canvas is narrower than most tooltip lines and would cut them off
        const tip = chart.config.options.plugins && chart.config.options.plugins.tooltip;
        const cb = tip && tip.callbacks;
        if (!cb || !window.matchMedia('(max-width: 600px)').matches) return;
        ['label', 'afterLabel'].forEach((key) => {
          const original = cb[key];
          if (typeof original !== 'function') return;
          cb[key] = function (ctx) {
            const out = original.call(this, ctx);
            return out == null ? out : [].concat(out).flatMap((line) => wrapLine(String(line), 34));
          };
        });
      },
    });
  }

  // Layout breathing room
  Chart.defaults.layout = Chart.defaults.layout || {};
  Chart.defaults.layout.padding = { top: 4, right: 8, bottom: 0, left: 4 };

  // Title — serif, left-aligned, prominent
  Chart.defaults.plugins.title.display = true;
  Chart.defaults.plugins.title.color = C.text;
  Chart.defaults.plugins.title.font = { family: C.serif, size: 22, weight: 'normal' };
  Chart.defaults.plugins.title.padding = { top: 4, bottom: 18 };
  Chart.defaults.plugins.title.align = 'start';

  // Legend
  Chart.defaults.plugins.legend.labels.color = C.textSecondary;
  Chart.defaults.plugins.legend.labels.font = { family: C.mono, size: 12 };
  Chart.defaults.plugins.legend.labels.padding = 16;

  // Tooltip
  Chart.defaults.plugins.tooltip.backgroundColor = C.bgCard;
  Chart.defaults.plugins.tooltip.borderColor = C.borderLight;
  Chart.defaults.plugins.tooltip.borderWidth = 1;
  Chart.defaults.plugins.tooltip.titleColor = C.text;
  Chart.defaults.plugins.tooltip.bodyColor = C.textSecondary;
  Chart.defaults.plugins.tooltip.titleFont = { family: C.mono, size: 12 };
  Chart.defaults.plugins.tooltip.bodyFont = { family: C.sans, size: 13 };
  Chart.defaults.plugins.tooltip.padding = 12;
  Chart.defaults.plugins.tooltip.cornerRadius = 0;

  // Cartesian scales — bigger ticks + axis titles so the chart reads at glance
  Chart.defaults.scale.grid.color = C.border;
  Chart.defaults.scale.grid.tickColor = C.border;
  Chart.defaults.scale.ticks.color = C.textMuted;
  Chart.defaults.scale.ticks.font = { family: C.mono, size: 12 };
  Chart.defaults.scale.title.display = true;
  Chart.defaults.scale.title.color = C.textSecondary;
  Chart.defaults.scale.title.font = { family: C.mono, size: 13 };
  Chart.defaults.scale.title.padding = { top: 10, bottom: 8 };
})();
