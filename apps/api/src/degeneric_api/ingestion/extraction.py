"""Browser-side extraction scripts.

The scripts run inside the rendered page. They return capped, structured data:
a site with thousands of elements must still produce a payload small enough to
store and compare. Every cap here is below the matching contract limit in
``degeneric_schemas.ingestion``; a change on one side needs the other side.

They are strings, not a build step: the API has no JavaScript bundle, and
``page.evaluate`` accepts a function expression directly.
"""

from __future__ import annotations

import struct

METADATA_JS = r"""() => {
  const absolute = (value) => {
    if (!value) return null;
    try {
      const url = new URL(value, location.href);
      return (url.protocol === 'http:' || url.protocol === 'https:') ? url.href.slice(0, 2048) : null;
    } catch (error) {
      return null;
    }
  };
  const meta = (name) => {
    const element = document.querySelector(`meta[name="${name}"], meta[property="${name}"]`);
    return element && element.content ? element.content.trim().slice(0, 2000) : null;
  };
  const icon = document.querySelector(
    'link[rel~="icon"], link[rel="shortcut icon"], link[rel="apple-touch-icon"]'
  );
  return {
    title: document.title ? document.title.trim().slice(0, 300) : null,
    description: meta('description') || meta('og:description'),
    canonical_url: absolute(document.querySelector('link[rel="canonical"]')?.getAttribute('href')),
    language: document.documentElement.lang ? document.documentElement.lang.trim().slice(0, 35) : null,
    charset: document.characterSet ? String(document.characterSet).slice(0, 40) : null,
    favicon_url: absolute(icon?.getAttribute('href')),
    viewport_meta: document.querySelector('meta[name="viewport"]')?.content?.slice(0, 300) || null,
    theme_hint: [
      document.documentElement.dataset.theme,
      document.body?.dataset.theme,
      document.documentElement.className,
      document.body?.className
    ].filter(Boolean).join(' ').slice(0, 300) || null,
    document: {
      width: Math.round(Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth || 0)),
      height: Math.round(Math.max(document.documentElement.scrollHeight, document.body?.scrollHeight || 0))
    }
  };
}"""


EXTRACT_JS = r"""() => {
  const LIMITS = {
    sections: 30, landmarks: 16, main: 8, headings: 60, paragraphs: 30,
    buttons: 30, links: 60, images: 60, forms: 8, repeated: 10,
    typography: 20, families: 10, sizes: 40, colors: 16, palette: 24,
    layout: 24, spacing: 32, radii: 16, widths: 16, backgrounds: 32
  };
  const round = (value) => Math.round(value * 10) / 10;
  const num = (value) => {
    const parsed = parseFloat(value);
    return Number.isFinite(parsed) ? round(parsed) : null;
  };
  const px = (value) => {
    const parsed = parseFloat(value);
    return Number.isFinite(parsed) ? Math.max(0, round(parsed)) : 0;
  };
  const boxOf = (element) => {
    const rect = element.getBoundingClientRect();
    return {
      x: round(rect.left + window.scrollX),
      y: round(rect.top + window.scrollY),
      width: Math.max(0, round(rect.width)),
      height: Math.max(0, round(rect.height))
    };
  };
  const visible = (element) => {
    if (!element) return false;
    const rect = element.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return false;
    const style = getComputedStyle(element);
    return style.display !== 'none' && style.visibility !== 'hidden' && parseFloat(style.opacity) > 0.01;
  };
  const textOf = (element, limit = 300) =>
    (element.innerText || element.textContent || '').replace(/\s+/g, ' ').trim().slice(0, limit);
  const escapePart = (value) =>
    window.CSS && CSS.escape ? CSS.escape(value) : String(value).replace(/[^a-zA-Z0-9_-]/g, '\\$&');

  const selectorFor = (element) => {
    const parts = [];
    let node = element;
    for (let depth = 0; node && node.nodeType === 1 && depth < 4; depth += 1) {
      let part = node.tagName.toLowerCase();
      const classes = (node.getAttribute('class') || '').trim().split(/\s+/).filter(Boolean).slice(0, 2);
      if (classes.length) part += '.' + classes.map(escapePart).join('.');
      const parent = node.parentElement;
      if (parent) {
        const siblings = Array.from(parent.children).filter((child) => child.tagName === node.tagName);
        if (siblings.length > 1) part += ':nth-of-type(' + (siblings.indexOf(node) + 1) + ')';
      }
      parts.unshift(part);
      const id = node.getAttribute('id');
      if (id) {
        parts.unshift('#' + escapePart(id));
        break;
      }
      node = node.parentElement;
    }
    return parts.join(' > ').slice(0, 400);
  };

  const colorOf = (value) => {
    if (!value) return null;
    const raw = value.trim();
    if (!raw || raw === 'transparent' || raw === 'rgba(0, 0, 0, 0)') return null;
    const match = raw.match(/^rgba?\(([^)]+)\)$/i);
    if (!match) return raw.slice(0, 40);
    const bits = match[1].split(/[\s,/]+/).filter(Boolean).map(Number);
    const [r, g, b] = bits;
    if ([r, g, b].some((value) => Number.isNaN(value))) return raw.slice(0, 40);
    const clamp = (value) => Math.max(0, Math.min(255, Math.round(value)));
    const hex = '#' + [r, g, b].map((value) => clamp(value).toString(16).padStart(2, '0')).join('');
    const alpha = bits.length > 3 ? bits[3] : 1;
    if (Number.isNaN(alpha) || alpha >= 0.999) return hex;
    return 'rgba(' + clamp(r) + ', ' + clamp(g) + ', ' + clamp(b) + ', ' + round(alpha) + ')';
  };

  const parentRoleOf = (element) => {
    let node = element.parentElement;
    while (node && node !== document.body) {
      const tag = node.tagName.toLowerCase();
      if (['header', 'nav', 'main', 'footer', 'section', 'form', 'article'].includes(tag)) {
        return tag === 'article' ? 'card' : tag;
      }
      node = node.parentElement;
    }
    return null;
  };

  const elementOf = (element, role, extra = {}) => ({
    role,
    selector: selectorFor(element),
    tag: element.tagName.toLowerCase(),
    text: textOf(element) || null,
    box: boxOf(element),
    parent_role: extra.parentRole ?? parentRoleOf(element),
    heading_level: extra.headingLevel ?? null,
    href: extra.href ?? null,
    src: extra.src ?? null,
    alt: extra.alt ?? null,
    field_count: extra.fieldCount ?? null
  });

  const pick = (selector, role, extra = {}, limit = 10) =>
    Array.from(document.querySelectorAll(selector))
      .filter((element) => visible(element))
      .slice(0, limit)
      .map((element) => elementOf(element, role, extra));

  // --- landmarks and containers -------------------------------------------
  const landmarks = [];
  const seenLandmarks = new Set();
  const addLandmark = (element, role) => {
    if (!element || seenLandmarks.has(element) || !visible(element)) return;
    seenLandmarks.add(element);
    landmarks.push(elementOf(element, role));
  };
  addLandmark(document.querySelector('header'), 'header');
  addLandmark(document.querySelector('nav'), 'nav');
  addLandmark(document.querySelector('main'), 'main');
  addLandmark(document.querySelector('footer'), 'footer');
  addLandmark(document.querySelector('aside'), 'aside');
  const roleMap = {
    banner: 'header', navigation: 'nav', main: 'main',
    contentinfo: 'footer', complementary: 'aside'
  };
  Array.from(document.querySelectorAll('[role]')).forEach((element) => {
    const role = roleMap[(element.getAttribute('role') || '').toLowerCase()];
    if (role) addLandmark(element, role);
  });

  const mainContainers = [];
  const seenMain = new Set();
  ['main', '[role="main"]'].forEach((selector) => {
    Array.from(document.querySelectorAll(selector)).forEach((element) => {
      if (seenMain.has(element) || !visible(element)) return;
      seenMain.add(element);
      mainContainers.push(elementOf(element, 'main'));
    });
  });
  Array.from(document.body ? document.body.children : [])
    .filter((element) => visible(element) && element.getBoundingClientRect().height > 120)
    .slice(0, LIMITS.main)
    .forEach((element) => {
      if (seenMain.has(element)) return;
      seenMain.add(element);
      mainContainers.push(elementOf(element, 'container'));
    });

  // --- sections and hero ---------------------------------------------------
  const sections = [];
  const sectionCandidates = Array.from(
    document.querySelectorAll('main > section, body > section, section, [role="region"]')
  ).filter((element) => visible(element) && !seenMain.has(element));
  sectionCandidates.slice(0, LIMITS.sections).forEach((element) => {
    const heading = element.querySelector('h1, h2, h3, h4, h5, h6');
    const label = element.getAttribute('aria-label') || textOf(heading || element, 120);
    const item = elementOf(element, 'section');
    if (!item.text && label) item.text = label;
    sections.push(item);
  });

  let hero = null;
  const heroElement =
    document.querySelector('[class*="hero" i], [id*="hero" i]') ||
    sectionCandidates.find((element) => {
      const heading = element.querySelector('h1');
      return heading && element.getBoundingClientRect().height >= window.innerHeight * 0.3;
    });
  if (heroElement && visible(heroElement)) {
    hero = elementOf(heroElement, 'hero');
    const heading = heroElement.querySelector('h1, h2');
    if (!hero.text && heading) hero.text = textOf(heading);
  }

  const headings = Array.from(document.querySelectorAll('h1, h2, h3, h4, h5, h6'))
    .filter((element) => visible(element) && textOf(element))
    .slice(0, LIMITS.headings)
    .map((element) => elementOf(element, 'heading', { headingLevel: Number(element.tagName[1]) }));

  const paragraphs = Array.from(document.querySelectorAll('p'))
    .filter((element) => visible(element) && textOf(element).length > 0)
    .slice(0, LIMITS.paragraphs)
    .map((element) => elementOf(element, 'paragraph'));

  const buttons = Array.from(
    document.querySelectorAll('button, [role="button"], input[type="submit"], input[type="button"]')
  )
    .filter((element) => visible(element))
    .slice(0, LIMITS.buttons)
    .map((element) => {
      const item = elementOf(element, 'button');
      if (!item.text && element.value) item.text = String(element.value).slice(0, 300);
      return item;
    });

  const links = Array.from(document.querySelectorAll('a[href]'))
    .filter((element) => visible(element))
    .slice(0, LIMITS.links)
    .map((element) =>
      elementOf(element, 'link', {
        href: element.href ? element.href.slice(0, 2048) : null
      })
    );

  const images = Array.from(document.querySelectorAll('img'))
    .filter((element) => {
      const rect = element.getBoundingClientRect();
      return (visible(element) || rect.width > 0) && (element.currentSrc || element.src);
    })
    .slice(0, LIMITS.images)
    .map((element) => {
      const src = element.currentSrc || element.src || '';
      // alt="" marks a decorative image; a missing attribute stays null so the
      // accessibility check can tell the two apart.
      return elementOf(element, 'image', {
        src: src.startsWith('data:') ? null : src.slice(0, 2048),
        alt: element.hasAttribute('alt')
          ? (element.getAttribute('alt') || '').slice(0, 300)
          : null
      });
    });

  const forms = Array.from(document.querySelectorAll('form'))
    .filter((element) => visible(element))
    .slice(0, LIMITS.forms)
    .map((element) =>
      elementOf(element, 'form', {
        fieldCount: element.querySelectorAll('input, select, textarea, [contenteditable="true"]').length
      })
    );

  // --- repeated components -------------------------------------------------
  const repeated = [];
  const containers = Array.from(
    document.querySelectorAll('main, section, ul, ol, div, article, [role="list"]')
  ).filter((element) => visible(element) && element.children.length >= 3);
  for (const parent of containers) {
    if (repeated.length >= LIMITS.repeated) break;
    const groups = new Map();
    Array.from(parent.children).forEach((child) => {
      if (!visible(child)) return;
      if (child.getBoundingClientRect().width < 80) return;
      const signature =
        child.tagName.toLowerCase() +
        '.' +
        Array.from(child.classList).sort().slice(0, 3).join('.');
      if (!groups.has(signature)) groups.set(signature, []);
      groups.get(signature).push(child);
    });
    for (const [signature, children] of groups) {
      if (children.length < 3) continue;
      if (repeated.some((group) => group.signature === signature)) continue;
      const tag = children[0].tagName.toLowerCase();
      repeated.push({
        signature: signature.slice(0, 200),
        role: tag === 'article' || tag === 'li' ? 'card' : 'container',
        count: Math.min(children.length, 1000),
        selector: selectorFor(parent),
        sample_text: textOf(children[0]) || null
      });
      if (repeated.length >= LIMITS.repeated) break;
    }
  }

  const counts = {
    sections: document.querySelectorAll('section').length,
    headings: document.querySelectorAll('h1, h2, h3, h4, h5, h6').length,
    paragraphs: document.querySelectorAll('p').length,
    buttons: document.querySelectorAll('button, [role="button"]').length,
    links: document.querySelectorAll('a[href]').length,
    images: document.querySelectorAll('img').length,
    forms: document.querySelectorAll('form').length
  };

  // --- typography ----------------------------------------------------------
  const textElements = Array.from(
    document.querySelectorAll(
      'h1, h2, h3, h4, h5, h6, p, a, button, li, span, label, input, textarea, select, blockquote, figcaption, td, th'
    )
  )
    .filter((element) => visible(element) && textOf(element).length > 0)
    .slice(0, 2500);

  const typographyMap = new Map();
  const familyMap = new Map();
  const sizeSet = new Set();
  const headingTypes = new Map();
  let bodyText = null;

  textElements.forEach((element) => {
    const style = getComputedStyle(element);
    const tag = element.tagName.toLowerCase();
    const headingLevel = /^h[1-6]$/.test(tag) ? Number(tag[1]) : null;
    const role = headingLevel
      ? 'heading-' + headingLevel
      : tag === 'a'
        ? 'link'
        : tag === 'button'
          ? 'button'
          : tag === 'p'
            ? 'paragraph'
            : 'text';
    const family = style.fontFamily.slice(0, 300);
    const size = num(style.fontSize) ?? 0;
    const weight = num(style.fontWeight) ?? 400;
    const lineHeight = style.lineHeight === 'normal' ? null : num(style.lineHeight);
    const letterSpacing = style.letterSpacing === 'normal' ? null : num(style.letterSpacing);
    const color = colorOf(style.color) || '#000000';
    sizeSet.add(size);

    familyMap.set(family, (familyMap.get(family) || 0) + 1);

    const key = [role, family, size, weight, lineHeight, letterSpacing, style.textAlign, color].join('|');
    if (!typographyMap.has(key)) {
      typographyMap.set(key, {
        role,
        font_family: family,
        font_size_px: size,
        font_weight: Math.round(weight),
        line_height_px: lineHeight,
        letter_spacing_px: letterSpacing,
        text_align: style.textAlign.slice(0, 32),
        color,
        element_count: 0,
        selectors: []
      });
    }
    const entry = typographyMap.get(key);
    entry.element_count += 1;
    if (entry.selectors.length < 5) entry.selectors.push(selectorFor(element));

    if (headingLevel && !headingTypes.has(headingLevel) && textOf(element)) {
      headingTypes.set(headingLevel, {
        level: headingLevel,
        font_family: family,
        font_size_px: size,
        font_weight: Math.round(weight),
        line_height_px: lineHeight,
        letter_spacing_px: letterSpacing,
        color
      });
    }
    if (!bodyText && tag === 'p' && textOf(element).length >= 40) {
      bodyText = {
        size,
        lineHeight
      };
    }
  });

  const typographyStyles = Array.from(typographyMap.values())
    .sort((a, b) => b.element_count - a.element_count)
    .slice(0, LIMITS.typography);

  const families = Array.from(familyMap.entries())
    .map(([family, count]) => ({ family, element_count: count }))
    .sort((a, b) => b.element_count - a.element_count)
    .slice(0, LIMITS.families);

  // --- colours -------------------------------------------------------------
  const colorMap = new Map();
  const addColor = (value, role, element) => {
    if (!value) return;
    if (!colorMap.has(value)) {
      colorMap.set(value, { value, role, element_count: 0, selectors: [] });
    }
    const entry = colorMap.get(value);
    entry.element_count += 1;
    if (entry.selectors.length < 5) entry.selectors.push(selectorFor(element));
  };

  const colorElements = Array.from(document.querySelectorAll('body *')).filter(visible).slice(0, 1500);
  colorElements.forEach((element) => {
    const style = getComputedStyle(element);
    const background = colorOf(style.backgroundColor);
    const text = colorOf(style.color);
    if (background) addColor(background, 'background', element);
    if (text && textOf(element)) addColor(text, 'text', element);
    if (parseFloat(style.borderTopWidth) > 0 && style.borderTopStyle !== 'none') {
      addColor(colorOf(style.borderTopColor), 'border', element);
    }
    const tag = element.tagName.toLowerCase();
    if (tag === 'button' || tag === 'a' || element.getAttribute('role') === 'button') {
      if (background) addColor(background, 'accent', element);
      if (text) addColor(text, 'accent', element);
    }
  });

  const palette = Array.from(colorMap.values())
    .sort((a, b) => b.element_count - a.element_count)
    .slice(0, LIMITS.palette);
  const colorsByRole = (role) => palette.filter((entry) => entry.role === role).slice(0, LIMITS.colors);

  // --- layout --------------------------------------------------------------
  const layoutTargets = [];
  const seenLayout = new Set();
  const addLayoutTarget = (element, role) => {
    if (!element || seenLayout.has(element) || !visible(element)) return;
    seenLayout.add(element);
    layoutTargets.push({ element, role });
  };
  landmarks.forEach((item) => {
    const element = document.querySelector(item.selector);
    addLayoutTarget(element, item.role);
  });
  sectionCandidates.slice(0, 8).forEach((element) => addLayoutTarget(element, 'section'));
  if (heroElement) addLayoutTarget(heroElement, 'hero');
  Array.from(document.querySelectorAll('button, [role="button"]'))
    .filter(visible)
    .slice(0, 4)
    .forEach((element) => addLayoutTarget(element, 'button'));
  Array.from(document.querySelectorAll('img'))
    .filter(visible)
    .slice(0, 3)
    .forEach((element) => addLayoutTarget(element, 'image'));

  const edges = (style, prefix) => ({
    top: px(style[prefix + 'Top']),
    right: px(style[prefix + 'Right']),
    bottom: px(style[prefix + 'Bottom']),
    left: px(style[prefix + 'Left'])
  });

  const layoutSamples = layoutTargets.slice(0, LIMITS.layout).map(({ element, role }) => {
    const style = getComputedStyle(element);
    const rect = element.getBoundingClientRect();
    const display = style.display;
    const isFlex = display.includes('flex');
    const isGrid = display.includes('grid');
    const radius = parseFloat(style.borderTopLeftRadius);
    return {
      role: role.slice(0, 32),
      selector: selectorFor(element),
      display: display.slice(0, 40),
      position: style.position.slice(0, 40),
      width_px: Math.max(0, round(rect.width)),
      height_px: Math.max(0, round(rect.height)),
      padding: edges(style, 'padding'),
      margin: edges(style, 'margin'),
      gap_px: isFlex || isGrid ? num(style.rowGap) : null,
      flex_direction: isFlex ? style.flexDirection.slice(0, 40) : null,
      flex_wrap: isFlex ? style.flexWrap.slice(0, 40) : null,
      justify_content: isFlex ? style.justifyContent.slice(0, 40) : null,
      align_items: isFlex ? style.alignItems.slice(0, 40) : null,
      grid_template_columns: isGrid ? style.gridTemplateColumns.slice(0, 400) : null,
      border_radius_px: Number.isFinite(radius) ? Math.max(0, round(radius)) : null,
      box_shadow: style.boxShadow === 'none' ? null : style.boxShadow.slice(0, 400),
      overflow_x: style.overflowX.slice(0, 32)
    };
  });

  const spacingCounts = new Map();
  const addSpacing = (value) => {
    if (!value || value <= 0) return;
    spacingCounts.set(value, (spacingCounts.get(value) || 0) + 1);
  };
  const spacingElements = Array.from(
    document.querySelectorAll('section, div, header, nav, main, footer, ul, li, article, p, h1, h2, h3, button, a')
  ).filter(visible).slice(0, 900);
  spacingElements.forEach((element) => {
    const style = getComputedStyle(element);
    ['padding', 'margin'].forEach((prefix) => {
      const values = edges(style, prefix);
      addSpacing(values.top);
      addSpacing(values.right);
      addSpacing(values.bottom);
      addSpacing(values.left);
    });
    if (style.display.includes('flex') || style.display.includes('grid')) {
      addSpacing(num(style.rowGap));
      addSpacing(num(style.columnGap));
    }
  });
  const spacingValues = Array.from(spacingCounts.entries())
    .map(([value, count]) => ({ value_px: value, count }))
    .sort((a, b) => b.count - a.count || a.value_px - b.value_px)
    .slice(0, LIMITS.spacing);

  const radii = new Set();
  spacingElements.forEach((element) => {
    const radius = parseFloat(getComputedStyle(element).borderTopLeftRadius);
    if (Number.isFinite(radius) && radius > 0) radii.add(round(radius));
  });

  const containerWidths = new Set();
  let maxContentWidth = null;
  Array.from(document.querySelectorAll('main, section, header, footer, nav, [class*="container"]'))
    .filter(visible)
    .slice(0, 200)
    .forEach((element) => {
      const rect = element.getBoundingClientRect();
      if (rect.width > 0) containerWidths.add(round(rect.width));
      const maxWidth = parseFloat(getComputedStyle(element).maxWidth);
      if (Number.isFinite(maxWidth) && maxWidth > 0) {
        maxContentWidth = Math.max(maxContentWidth || 0, round(maxWidth));
      }
    });

  // --- assets --------------------------------------------------------------
  const imageAssets = images
    .filter((item) => item.src)
    .slice(0, LIMITS.images)
    .map((item) => {
      const element = document.querySelector(item.selector);
      const natural = element && element.tagName === 'IMG' ? element : null;
      const match = (item.src || '').match(/\.([a-zA-Z0-9]{2,5})(?:[?#]|$)/);
      return {
        url: item.src,
        alt: item.alt,
        rendered_width: item.box.width,
        rendered_height: item.box.height,
        natural_width: natural && natural.naturalWidth ? natural.naturalWidth : null,
        natural_height: natural && natural.naturalHeight ? natural.naturalHeight : null,
        format: match ? match[1].toLowerCase() : null,
        selector: item.selector
      };
    });

  const backgroundImages = [];
  const seenBackgrounds = new Set();
  colorElements.forEach((element) => {
    if (backgroundImages.length >= LIMITS.backgrounds) return;
    const background = getComputedStyle(element).backgroundImage;
    if (!background || background === 'none' || !background.includes('url(')) return;
    const match = background.match(/url\(["']?(.*?)["']?\)/);
    if (!match || !match[1] || match[1].startsWith('data:')) return;
    let url;
    try {
      url = new URL(match[1], location.href).href;
    } catch (error) {
      return;
    }
    if (seenBackgrounds.has(url)) return;
    seenBackgrounds.add(url);
    const rect = element.getBoundingClientRect();
    backgroundImages.push({
      url: url.slice(0, 2048),
      selector: selectorFor(element),
      element_width: Math.max(0, round(rect.width)),
      element_height: Math.max(0, round(rect.height))
    });
  });

  // --- DOM summary ---------------------------------------------------------
  let elementCount = 0;
  let maxDepth = 0;
  const walk = (node, depth) => {
    if (depth > 200) return;
    for (const child of node.children) {
      elementCount += 1;
      if (depth > maxDepth) maxDepth = depth;
      walk(child, depth + 1);
    }
  };
  walk(document.documentElement, 1);

  const documentSize = {
    width: Math.round(Math.max(document.documentElement.scrollWidth, document.body?.scrollWidth || 0)),
    height: Math.round(Math.max(document.documentElement.scrollHeight, document.body?.scrollHeight || 0))
  };

  return {
    structure: {
      sections,
      landmarks: landmarks.slice(0, LIMITS.landmarks),
      main_containers: mainContainers.slice(0, LIMITS.main),
      hero,
      headings,
      paragraphs,
      buttons,
      links,
      images,
      forms,
      repeated_groups: repeated,
      counts,
      heading_outline: headings.map((heading) => heading.heading_level).filter(Boolean)
    },
    styles: {
      typography: {
        styles: typographyStyles,
        families,
        sizes_px: Array.from(sizeSet).sort((a, b) => a - b).slice(0, LIMITS.sizes),
        headings: Array.from(headingTypes.values()).sort((a, b) => a.level - b.level),
        body_text_px: bodyText ? bodyText.size : null,
        body_line_height_px: bodyText ? bodyText.lineHeight : null
      },
      colors: {
        palette: palette.map((entry) => ({ ...entry, selectors: entry.selectors.slice(0, 5) })),
        text: colorsByRole('text').map((entry) => ({ ...entry, selectors: entry.selectors.slice(0, 5) })),
        background: colorsByRole('background').map((entry) => ({ ...entry, selectors: entry.selectors.slice(0, 5) })),
        border: colorsByRole('border').map((entry) => ({ ...entry, selectors: entry.selectors.slice(0, 5) })),
        accent: colorsByRole('accent').map((entry) => ({ ...entry, selectors: entry.selectors.slice(0, 5) }))
      },
      layout: {
        samples: layoutSamples,
        spacing_values: spacingValues,
        radii_px: Array.from(radii).sort((a, b) => a - b).slice(0, LIMITS.radii),
        container_widths_px: Array.from(containerWidths).sort((a, b) => a - b).slice(0, LIMITS.widths),
        max_content_width_px: maxContentWidth
      },
      assets: {
        images: imageAssets,
        background_images: backgroundImages
      }
    },
    dom: {
      element_count: elementCount,
      max_depth: maxDepth,
      text_length: (document.body?.innerText || '').length,
      document: documentSize,
      viewport: { width: window.innerWidth, height: window.innerHeight },
      has_horizontal_overflow:
        document.documentElement.scrollWidth > window.innerWidth + 1
    }
  };
}"""


def read_png_size(data: bytes) -> tuple[int, int]:
    """Read a PNG's pixel size from its IHDR chunk.

    Keeps the API free of an image library for one small job. Returns
    ``(0, 0)`` for a byte sequence that is not a PNG.
    """
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return (0, 0)
    width, height = struct.unpack(">II", data[16:24])
    return (int(width), int(height))
