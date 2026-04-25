import streamlit as st

from spg.ui.iconography import build_icon_css_rules

def apply_styles():
    style_html = """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Lexend:wght@300;400;600&family=Outfit:wght@400;600;800&display=swap');

    :root {
        --primary: #c0e22a;
        --primary-dark: #8fad00;
        --primary-glow: rgba(192, 226, 42, 0.25);
        --primary-soft: rgba(192, 226, 42, 0.12);
        --accent: #1af0a0;
        --accent-warm: #ff8a4c;
        --bg-dark: #111318;
        --bg-darker: #0a0c10;
        --bg-elevated: #171b22;
        --card-bg: rgba(255, 255, 255, 0.045);
        --card-strong: rgba(255, 255, 255, 0.08);
        --glass-blur: blur(16px);
        --border: rgba(255, 255, 255, 0.09);
        --text-strong: rgba(255, 255, 255, 0.96);
        --text-body: rgba(244, 247, 250, 0.9);
        --text-muted: rgba(229, 236, 244, 0.8);
        --text-soft: rgba(210, 220, 230, 0.72);
        --text-on-light: #12161d;
        --text-on-light-soft: #39424f;
        --surface-light: rgba(248, 250, 252, 0.96);
        --input-bg: rgba(255, 255, 255, 0.1);
        --input-bg-focus: rgba(255, 255, 255, 0.135);
        --select-bg: rgba(24, 29, 37, 0.94);
        --select-bg-hover: rgba(31, 37, 47, 0.98);
        --dropdown-bg: rgba(18, 22, 29, 0.98);
        --dropdown-bg-hover: rgba(192, 226, 42, 0.14);
        --dropdown-border: rgba(255, 255, 255, 0.12);
        --muted: var(--text-muted);
        --shadow: 0 20px 45px rgba(0,0,0,0.28);
    }

    html, body, [data-testid="stAppViewContainer"] {
        background-color: var(--bg-dark);
        font-family: 'Lexend', sans-serif;
        color: var(--text-body);
        color-scheme: dark;
    }

    [data-testid="stAppViewContainer"] {
        background:
            radial-gradient(circle at top left, rgba(192, 226, 42, 0.12), transparent 30%),
            radial-gradient(circle at top right, rgba(26, 240, 160, 0.1), transparent 28%),
            linear-gradient(180deg, #131720 0%, #0b0d12 100%);
    }

    [data-testid="stAppViewBlockContainer"] {
        padding-top: 1.4rem;
        padding-bottom: 3rem;
        max-width: 1320px;
    }


    h1, h2, h3 {
        font-family: 'Outfit', sans-serif;
        color: var(--text-strong);
    }

    .spg-inline-icon {
        width: var(--icon-size, 20px);
        height: var(--icon-size, 20px);
        display: inline-flex;
        align-items: center;
        justify-content: center;
        flex: 0 0 auto;
        background-color: currentColor;
        -webkit-mask-image: var(--icon-mask);
        mask-image: var(--icon-mask);
        -webkit-mask-repeat: no-repeat;
        mask-repeat: no-repeat;
        -webkit-mask-position: center;
        mask-position: center;
        -webkit-mask-size: contain;
        mask-size: contain;
    }

    /* __SPG_ICON_RULES__ */

    .spg-card-icon {
        color: var(--primary);
    }

    /* Glassmorphism Cards */
    .spg-card {
        background:
            linear-gradient(180deg, rgba(255,255,255,0.06), rgba(255,255,255,0.035));
        backdrop-filter: var(--glass-blur);
        border-radius: 18px;
        padding: 22px;
        border: 1px solid var(--border);
        margin-bottom: 20px;
        transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
        box-shadow: var(--shadow);
    }
    .spg-card:hover {
        border-color: rgba(192, 226, 42, 0.3);
        transform: translateY(-2px);
        box-shadow: 0 24px 48px rgba(0,0,0,0.3);
    }

    .spg-card-head {
        display: flex;
        justify-content: space-between;
        align-items: start;
        gap: 0.8rem;
        margin-bottom: 0.45rem;
    }

    .spg-card-label {
        font-size: 0.85rem;
        color: var(--text-muted, rgba(229,236,244,0.8));
        text-transform: uppercase;
        letter-spacing: 0.05em;
    }

    .spg-card-icon {
        color: var(--primary);
        opacity: 0.92;
    }

    .spg-card-value {
        font-size: 2rem;
        font-weight: 800;
        color: var(--text-strong, white);
        font-family: 'Outfit', sans-serif;
    }

    .spg-card-unit {
        font-size: 1rem;
        color: var(--text-soft, rgba(210,220,230,0.72));
    }

    .spg-shell {
        display: flex;
        justify-content: space-between;
        align-items: end;
        gap: 1rem;
        margin: 0.3rem 0 1.2rem;
        padding: 1.25rem 1.35rem;
        background: linear-gradient(135deg, rgba(255,255,255,0.05), rgba(255,255,255,0.025));
        border: 1px solid color-mix(in srgb, var(--shell-accent, var(--border)) 22%, var(--border));
        border-radius: 22px;
        box-shadow: var(--shadow);
        backdrop-filter: var(--glass-blur);
    }

    .spg-shell-user {
        display: flex;
        align-items: center;
        gap: 0.95rem;
    }

    .spg-brand-logo {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        width: var(--brand-logo-width, 84px);
        min-width: var(--brand-logo-width, 84px);
    }

    .spg-brand-logo img {
        display: block;
        width: 100%;
        height: auto;
        filter: drop-shadow(0 12px 24px rgba(0, 0, 0, 0.18));
    }

    .spg-shell-brand-mark {
        padding: 0.6rem;
        border-radius: 18px;
        background: rgba(255,255,255,0.06);
        border: 1px solid color-mix(in srgb, var(--shell-accent, #c0e22a) 26%, rgba(255,255,255,0.08));
    }

    .spg-shell-kicker {
        font-size: 0.76rem;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        color: color-mix(in srgb, var(--shell-accent, var(--primary)) 72%, white 28%);
        margin-bottom: 0.25rem;
    }

    .spg-shell-title {
        font-family: 'Outfit', sans-serif;
        font-size: 1.55rem;
        font-weight: 700;
        line-height: 1.1;
    }

    .spg-shell-tagline {
        margin-top: 0.3rem;
        color: var(--text-soft);
        font-size: 0.92rem;
        line-height: 1.45;
        max-width: 34rem;
    }

    .spg-shell-subtitle {
        display: inline-flex;
        align-items: center;
        gap: 0.55rem;
        margin-top: 0.45rem;
        color: var(--text-muted);
        font-size: 0.9rem;
    }

    .spg-shell-subtitle .spg-avatar {
        box-shadow: none;
        border-width: 1px;
    }

    .spg-shell-meta {
        display: flex;
        flex-wrap: wrap;
        gap: 0.55rem;
    }

    .spg-pill {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        padding: 0.45rem 0.75rem;
        border-radius: 999px;
        font-size: 0.78rem;
        letter-spacing: 0.03em;
        border: 1px solid var(--border);
        background: rgba(255,255,255,0.04);
        color: var(--text-strong);
    }

    .spg-pill strong {
        color: var(--text-strong);
    }

    .spg-pill-row {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
        margin: 0.35rem 0 0.45rem;
    }

    .spg-pill-highlight {
        background: linear-gradient(135deg, var(--primary), var(--primary-dark));
        color: #111318;
        border-color: transparent;
        box-shadow: 0 10px 24px rgba(192, 226, 42, 0.18);
    }

    .spg-pill-highlight strong {
        color: #111318;
    }

    .spg-pill-info {
        background: rgba(111, 227, 255, 0.12);
        border-color: rgba(111, 227, 255, 0.28);
        color: #d8f8ff;
    }

    .spg-pill-info strong {
        color: #ffffff;
    }

    .spg-pill-success {
        background: rgba(26, 240, 160, 0.12);
        border-color: rgba(26, 240, 160, 0.24);
        color: #d7fff0;
    }

    .spg-pill-success strong {
        color: #ffffff;
    }

    .spg-pill-warning {
        background: rgba(255, 179, 71, 0.14);
        border-color: rgba(255, 179, 71, 0.24);
        color: #fff0d6;
    }

    .spg-pill-warning strong {
        color: #ffffff;
    }

    .spg-pill-danger {
        background: rgba(255, 122, 89, 0.14);
        border-color: rgba(255, 122, 89, 0.28);
        color: #ffe2da;
    }

    .spg-pill-danger strong {
        color: #ffffff;
    }

    .spg-pill-muted {
        background: rgba(255,255,255,0.045);
        border-color: rgba(255,255,255,0.08);
        color: var(--text-soft);
    }

    .spg-pill-muted strong {
        color: var(--text-body);
    }

    .spg-avatar {
        width: var(--avatar-size, 56px);
        min-width: var(--avatar-size, 56px);
        height: var(--avatar-size, 56px);
        border-radius: 20px;
        overflow: hidden;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        background: linear-gradient(135deg, rgba(192,226,42,0.16), rgba(26,240,160,0.12));
        border: 1px solid rgba(255,255,255,0.1);
        box-shadow: 0 14px 28px rgba(0,0,0,0.24);
    }

    .spg-avatar img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
    }

    .spg-avatar-fallback {
        font-family: 'Outfit', sans-serif;
        font-size: calc(var(--avatar-size, 56px) * 0.32);
        font-weight: 800;
        color: var(--text-strong);
        letter-spacing: 0.04em;
    }

    .spg-section-head {
        display: flex;
        align-items: center;
        gap: 0.7rem;
        margin: 0.2rem 0 0.25rem;
    }

    .spg-section-head h2 {
        margin: 0;
    }

    .spg-section-icon-wrap {
        width: 36px;
        height: 36px;
        border-radius: 12px;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        background: rgba(192, 226, 42, 0.1);
        color: var(--primary);
        border: 1px solid rgba(192, 226, 42, 0.16);
        box-shadow: inset 0 1px 0 rgba(255,255,255,0.08);
    }

    .spg-section-icon {
        color: inherit;
    }

    .spg-panel {
        position: relative;
        padding: 1.1rem 1.2rem 1rem;
        border-radius: 18px;
        background: linear-gradient(180deg, rgba(255,255,255,0.045), rgba(255,255,255,0.025));
        border: 1px solid var(--border);
        box-shadow: var(--shadow);
        margin-bottom: 1rem;
        overflow: hidden;
    }

    .spg-panel::before {
        content: "";
        position: absolute;
        inset: 0 auto 0 0;
        width: 4px;
        background: var(--panel-accent, var(--primary));
    }

    .spg-panel-title {
        font-family: 'Outfit', sans-serif;
        font-size: 1.02rem;
        font-weight: 700;
        margin-bottom: 0.7rem;
        color: var(--text-strong);
    }

    .spg-panel-body ul {
        margin: 0;
        padding-left: 1.1rem;
        color: var(--muted);
    }

    .spg-panel-body li + li {
        margin-top: 0.38rem;
    }

    .spg-empty-state {
        padding: 1.2rem 1.25rem;
        border-radius: 18px;
        border: 1px dashed rgba(255,255,255,0.18);
        background: rgba(255,255,255,0.03);
        margin: 0.5rem 0 1rem;
    }

    .spg-empty-title {
        font-family: 'Outfit', sans-serif;
        font-size: 1rem;
        font-weight: 700;
        margin-bottom: 0.35rem;
        color: var(--text-strong);
    }

    .spg-empty-description {
        color: var(--muted);
        font-size: 0.92rem;
        line-height: 1.5;
    }

    .spg-visual-story {
        position: relative;
        display: grid;
        grid-template-columns: minmax(0, 1.6fr) auto;
        gap: 1rem;
        align-items: center;
        padding: 1.2rem 1.25rem;
        border-radius: 22px;
        border: 1px solid color-mix(in srgb, var(--story-accent, var(--primary)) 26%, var(--border));
        background:
            radial-gradient(circle at top right, color-mix(in srgb, var(--story-accent, var(--primary)) 18%, transparent) 0%, transparent 36%),
            linear-gradient(135deg, rgba(255,255,255,0.06), rgba(255,255,255,0.03));
        box-shadow: var(--shadow);
        overflow: hidden;
        margin: 0 0 1rem;
    }

    .spg-visual-story::before {
        content: "";
        position: absolute;
        inset: 0 auto 0 0;
        width: 5px;
        background: var(--story-accent, var(--primary));
    }

    .spg-visual-story-copy {
        position: relative;
        z-index: 1;
    }

    .spg-visual-story-kicker {
        font-size: 0.76rem;
        text-transform: uppercase;
        letter-spacing: 0.12em;
        color: color-mix(in srgb, var(--story-accent, var(--primary)) 72%, white 28%);
        margin-bottom: 0.3rem;
    }

    .spg-visual-story-title {
        font-family: 'Outfit', sans-serif;
        font-size: 1.35rem;
        font-weight: 700;
        color: var(--text-strong);
        line-height: 1.1;
    }

    .spg-visual-story-description {
        margin-top: 0.45rem;
        color: var(--text-muted);
        font-size: 0.94rem;
        line-height: 1.5;
        max-width: 42rem;
    }

    .spg-visual-story-copy .spg-pill-row {
        margin-top: 0.8rem;
        margin-bottom: 0;
    }

    .spg-visual-story-media {
        position: relative;
        z-index: 1;
        display: flex;
        align-items: center;
        justify-content: flex-end;
        gap: 0.85rem;
    }

    .spg-visual-story-logo {
        padding: 0.75rem;
        border-radius: 20px;
        background: rgba(255,255,255,0.08);
        border: 1px solid color-mix(in srgb, var(--story-accent, var(--primary)) 24%, rgba(255,255,255,0.08));
    }

    .spg-visual-story-avatars {
        display: flex;
        align-items: center;
    }

    .spg-visual-story-avatars .spg-avatar {
        margin-left: -0.55rem;
        border: 2px solid rgba(10, 12, 16, 0.82);
        box-shadow: 0 10px 24px rgba(0,0,0,0.18);
    }

    .spg-visual-story-avatars .spg-avatar:first-child {
        margin-left: 0;
    }

    .spg-exercise-thumb {
        position: relative;
        width: 100%;
        aspect-ratio: 16 / 9;
        overflow: hidden;
        border-radius: 18px;
        border: 1px solid rgba(255,255,255,0.1);
        background: linear-gradient(135deg, rgba(255,255,255,0.08), rgba(255,255,255,0.03));
        box-shadow: 0 16px 34px rgba(0,0,0,0.18);
    }

    .spg-exercise-thumb-compact {
        max-width: 320px;
    }

    .spg-exercise-thumb img {
        display: block;
        width: 100%;
        height: 100%;
        object-fit: cover;
    }

    .spg-exercise-card {
        padding: 0;
        overflow: hidden;
        border-top: none !important;
    }

    .spg-exercise-card-active {
        border-color: rgba(192, 226, 42, 0.42);
        box-shadow: 0 24px 48px rgba(0, 0, 0, 0.3), 0 0 0 1px rgba(192, 226, 42, 0.18);
    }

    .spg-exercise-card-thumb-wrap {
        position: relative;
        padding: 0.75rem 0.75rem 0;
    }

    .spg-exercise-card-thumb-wrap .spg-exercise-thumb {
        border-radius: 20px;
        box-shadow: none;
        border-color: rgba(255,255,255,0.08);
    }

    .spg-exercise-card-id,
    .spg-exercise-card-level,
    .spg-exercise-card-video-flag {
        position: absolute;
        z-index: 2;
        backdrop-filter: blur(12px);
        border: 1px solid rgba(255,255,255,0.14);
        box-shadow: 0 8px 24px rgba(0,0,0,0.18);
    }

    .spg-exercise-card-id {
        top: 1.2rem;
        left: 1.2rem;
        padding: 0.26rem 0.55rem;
        border-radius: 999px;
        background: rgba(10, 12, 16, 0.68);
        color: var(--primary);
        font-family: 'Outfit', sans-serif;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
    }

    .spg-exercise-card-level {
        top: 1.2rem;
        right: 1.2rem;
        padding: 0.28rem 0.62rem;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.03em;
        color: #0f1318;
        background: rgba(255,255,255,0.92);
    }

    .spg-exercise-card-level-success {
        background: rgba(26, 240, 160, 0.9);
    }

    .spg-exercise-card-level-warning {
        background: rgba(255, 138, 76, 0.92);
    }

    .spg-exercise-card-level-danger {
        background: rgba(255, 122, 89, 0.92);
    }

    .spg-exercise-card-video-flag {
        left: 1.2rem;
        bottom: 1rem;
        padding: 0.28rem 0.62rem;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.03em;
        color: white;
        background: rgba(10, 12, 16, 0.72);
    }

    .spg-exercise-card-body {
        padding: 1rem 1rem 1.1rem;
    }

    .spg-exercise-card-name {
        font-family: 'Outfit', sans-serif;
        font-size: 1.05rem;
        font-weight: 700;
        color: var(--text-strong);
        line-height: 1.25;
    }

    .spg-exercise-card-preview {
        margin-top: 0.45rem;
        color: var(--text-muted);
        font-size: 0.9rem;
        line-height: 1.48;
        min-height: 2.7rem;
    }

    .spg-exercise-card-meta {
        display: flex;
        flex-wrap: wrap;
        gap: 0.45rem;
        margin-top: 0.8rem;
    }

    .spg-exercise-card-meta .spg-pill-row {
        margin: 0;
    }

    .spg-exercise-card-stats {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 0.6rem;
        margin-top: 0.9rem;
        padding-top: 0.9rem;
        border-top: 1px solid rgba(255,255,255,0.08);
    }

    .spg-exercise-card-stat {
        display: flex;
        flex-direction: column;
        gap: 0.14rem;
    }

    .spg-exercise-card-stat-label {
        font-size: 0.72rem;
        color: var(--text-soft);
        text-transform: uppercase;
        letter-spacing: 0.08em;
    }

    .spg-exercise-card-stat-value {
        font-family: 'Outfit', sans-serif;
        font-size: 0.98rem;
        font-weight: 700;
        color: var(--text-strong);
    }

    .spg-exercise-focus-shell {
        padding: 1.1rem 1.2rem;
        border-radius: 22px;
        background:
            radial-gradient(circle at top right, rgba(111, 227, 255, 0.16), transparent 34%),
            linear-gradient(135deg, rgba(255,255,255,0.06), rgba(255,255,255,0.03));
        border: 1px solid rgba(255,255,255,0.09);
        box-shadow: var(--shadow);
        margin-bottom: 1rem;
    }

    .spg-exercise-focus-title {
        font-family: 'Outfit', sans-serif;
        font-size: 1.2rem;
        font-weight: 700;
        color: var(--text-strong);
    }

    .spg-exercise-focus-copy {
        margin-top: 0.35rem;
        color: var(--text-muted);
        font-size: 0.94rem;
        line-height: 1.5;
    }

    .stButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        background: linear-gradient(135deg, var(--primary), var(--primary-dark));
        color: var(--text-on-light);
        border: none;
        border-radius: 12px;
        padding: 10px 20px;
        font-weight: 700;
        letter-spacing: 0.02em;
        transition: all 0.25s ease;
        box-shadow: 0 4px 18px var(--primary-glow);
        display: flex;
        align-items: center;
        justify-content: center;
        gap: 0.45rem;
    }
    .stButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 8px 28px var(--primary-glow);
        border: none;
        color: var(--text-on-light);
    }
    .stButton > button:active,
    div[data-testid="stFormSubmitButton"] > button:active {
        transform: translateY(0px);
    }

    .stButton > button *,
    .stButton > button:hover *,
    div[data-testid="stFormSubmitButton"] > button *,
    div[data-testid="stFormSubmitButton"] > button:hover *,
    [data-testid="stDownloadButton"] button *,
    [data-testid="stDownloadButton"] button:hover * {
        color: inherit !important;
    }
    
    div[data-testid="stButton"] button[kind="secondary"],
    div[data-testid="stFormSubmitButton"] button[kind="secondary"] {
        background: rgba(255, 255, 255, 0.05);
        border: 1px solid var(--border);
        color: var(--text-strong);
        box-shadow: none;
    }
    div[data-testid="stButton"] button[kind="secondary"]:hover,
    div[data-testid="stFormSubmitButton"] button[kind="secondary"]:hover {
        background: rgba(255, 255, 255, 0.1);
        border-color: var(--primary);
        color: var(--text-strong);
        box-shadow: none;
    }

    div[data-testid="stFormSubmitButton"] > button:focus,
    div[data-testid="stFormSubmitButton"] > button:focus-visible,
    .stButton > button:focus,
    .stButton > button:focus-visible,
    [data-testid="stDownloadButton"] button:focus,
    [data-testid="stDownloadButton"] button:focus-visible {
        outline: 2px solid rgba(192, 226, 42, 0.45) !important;
        outline-offset: 2px !important;
    }

    [data-testid="stDownloadButton"] button {
        background: var(--surface-light) !important;
        color: var(--text-on-light) !important;
        border: 1px solid rgba(17, 19, 24, 0.12) !important;
        box-shadow: 0 10px 24px rgba(0, 0, 0, 0.12) !important;
    }

    [data-testid="stDownloadButton"] button:hover {
        background: linear-gradient(135deg, var(--primary), var(--accent)) !important;
        color: var(--text-on-light) !important;
        border-color: transparent !important;
    }

    .stTextInput > div > div > input,
    [data-testid="stTextInput"] input,
    .stTextArea > div > div > textarea,
    [data-testid="stTextArea"] textarea,
    .stNumberInput input,
    [data-testid="stNumberInput"] input,
    .stDateInput input,
    [data-testid="stDateInputField"] input,
    .stTimeInput input,
    [data-testid="stTimeInput"] input,
    .stMultiSelect [data-baseweb="select"] > div,
    [data-testid="stMultiSelect"] [data-baseweb="select"] > div,
    .stNumberInput > div > div,
    [data-testid="stNumberInput"] > div,
    [data-testid="stNumberInput"] > div > div,
    [data-testid="stTextInput"] > div,
    [data-testid="stTextArea"] > div,
    .stSelectbox > div > div > div,
    [data-testid="stSelectbox"] > div > div,
    .stDateInput > div > div,
    .stTimeInput > div > div,
    [data-baseweb="input"] > div,
    [data-baseweb="base-input"],
    [data-baseweb="textarea"] {
        background-color: var(--input-bg) !important;
        color: var(--text-strong) !important;
        border: 1px solid rgba(255, 255, 255, 0.18) !important;
        border-radius: 12px !important;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.04) !important;
    }

    .stTextArea textarea,
    .stTextInput input,
    [data-testid="stTextInput"] input,
    [data-testid="stTextArea"] textarea,
    .stNumberInput input,
    [data-testid="stNumberInput"] input,
    .stDateInput input,
    .stTimeInput input,
    .stMultiSelect input,
    [data-testid="stMultiSelect"] input,
    [data-baseweb="input"] input,
    [data-baseweb="base-input"] input,
    [data-baseweb="textarea"] textarea {
        line-height: 1.45;
        color: var(--text-strong) !important;
    }

    .stTextInput > div > div > input:focus,
    [data-testid="stTextInput"] input:focus,
    .stTextArea > div > div > textarea:focus,
    [data-testid="stTextArea"] textarea:focus,
    .stNumberInput input:focus,
    [data-testid="stNumberInput"] input:focus,
    .stDateInput input:focus,
    .stTimeInput input:focus,
    .stMultiSelect:focus-within [data-baseweb="select"] > div,
    [data-testid="stMultiSelect"]:focus-within [data-baseweb="select"] > div,
    .stNumberInput > div:focus-within > div,
    [data-testid="stNumberInput"]:focus-within > div,
    [data-testid="stNumberInput"]:focus-within > div > div,
    [data-testid="stTextInput"]:focus-within > div,
    [data-testid="stTextArea"]:focus-within > div,
    [data-testid="stSelectbox"]:focus-within > div > div,
    .stDateInput:focus-within > div > div,
    .stTimeInput:focus-within > div > div,
    [data-baseweb="input"]:focus-within > div,
    [data-baseweb="base-input"]:focus-within,
    [data-baseweb="textarea"]:focus-within {
        background-color: var(--input-bg-focus) !important;
        border-color: rgba(192, 226, 42, 0.34) !important;
        box-shadow: 0 0 0 1px rgba(192, 226, 42, 0.2) !important;
    }

    [data-testid="stSelectbox"] [data-baseweb="select"] > div,
    [data-testid="stMultiSelect"] [data-baseweb="select"] > div,
    [data-testid="stSelectbox"] [data-baseweb="select"] > div:hover,
    [data-testid="stMultiSelect"] [data-baseweb="select"] > div:hover,
    [data-testid="stSelectbox"] [data-baseweb="select"] > div:focus-within {
        background-color: var(--select-bg) !important;
        color: var(--text-strong) !important;
        border: 1px solid rgba(255, 255, 255, 0.22) !important;
        box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.05) !important;
    }

    [data-testid="stSelectbox"] [data-baseweb="select"] > div:hover,
    [data-testid="stMultiSelect"] [data-baseweb="select"] > div:hover {
        background-color: var(--select-bg-hover) !important;
        border-color: rgba(192, 226, 42, 0.22) !important;
    }

    [data-testid="stSelectbox"] [data-baseweb="select"] span,
    [data-testid="stSelectbox"] [data-baseweb="select"] div,
    [data-testid="stSelectbox"] [data-baseweb="select"] input,
    [data-testid="stMultiSelect"] [data-baseweb="select"] span,
    [data-testid="stMultiSelect"] [data-baseweb="select"] div,
    [data-testid="stMultiSelect"] [data-baseweb="select"] input {
        color: var(--text-strong) !important;
        opacity: 1 !important;
    }

    [data-testid="stSelectbox"] [data-baseweb="select"] p,
    [data-testid="stSelectbox"] [data-baseweb="select"] [data-testid="stMarkdownContainer"] *,
    [data-testid="stMultiSelect"] [data-baseweb="select"] p,
    [data-testid="stMultiSelect"] [data-baseweb="select"] [data-testid="stMarkdownContainer"] * {
        color: var(--text-strong) !important;
        opacity: 1 !important;
    }

    [data-testid="stSelectbox"] [data-baseweb="select"] input::placeholder,
    [data-testid="stMultiSelect"] [data-baseweb="select"] input::placeholder {
        color: rgba(236, 241, 247, 0.9) !important;
        opacity: 1 !important;
    }

    [data-testid="stMultiSelect"] [data-baseweb="tag"] {
        background: rgba(192, 226, 42, 0.16) !important;
        border: 1px solid rgba(192, 226, 42, 0.2) !important;
        color: var(--text-strong) !important;
    }

    [data-testid="stMultiSelect"] [data-baseweb="tag"] *,
    [data-testid="stMultiSelect"] [data-baseweb="tag"] svg {
        color: var(--text-strong) !important;
        fill: var(--text-strong) !important;
    }

    .stDateInput svg,
    .stTimeInput svg,
    .stSelectbox svg,
    .stMultiSelect svg {
        color: var(--text-strong) !important;
        fill: var(--text-strong) !important;
    }

    [data-testid="stForm"] {
        color: var(--text-body);
    }

    [data-testid="stForm"] [data-testid="stWidgetLabel"] *,
    [data-testid="stForm"] .stCaption *,
    [data-testid="stForm"] label * {
        color: var(--text-strong) !important;
    }

    .stNumberInput button,
    [data-testid="stNumberInput"] button {
        background: rgba(255, 255, 255, 0.06) !important;
        color: var(--text-strong) !important;
        border: 1px solid rgba(255, 255, 255, 0.08) !important;
        border-radius: 10px !important;
        box-shadow: none !important;
    }

    .stNumberInput button:hover,
    [data-testid="stNumberInput"] button:hover {
        background: rgba(192, 226, 42, 0.14) !important;
        color: var(--text-strong) !important;
        border-color: rgba(192, 226, 42, 0.28) !important;
    }

    .stNumberInput button svg,
    [data-testid="stNumberInput"] button svg,
    .stNumberInput button span,
    [data-testid="stNumberInput"] button span {
        fill: var(--text-strong) !important;
        color: var(--text-strong) !important;
    }

    label[data-testid="stWidgetLabel"],
    label[data-testid="stWidgetLabel"] p,
    label[data-testid="stWidgetLabel"] span,
    [data-testid="stWidgetLabel"] p,
    [data-testid="stWidgetLabel"] span,
    .stSelectbox label p,
    .stTextInput label p,
    .stTextArea label p,
    .stNumberInput label p,
    .stDateInput label p,
    .stTimeInput label p,
    .stMultiSelect label p,
    .stSlider label p,
    .stSlider label div,
    .stCheckbox label span,
    .stRadio label span,
    .stMarkdown strong {
        color: var(--text-strong) !important;
    }

    [data-testid="stWidgetLabelHelp"],
    [data-testid="stWidgetLabelHelp"] * {
        color: var(--text-soft) !important;
    }

    div[data-baseweb="select"] > div {
        background-color: var(--select-bg) !important;
        border: 1px solid rgba(255, 255, 255, 0.18) !important;
        border-radius: 12px !important;
    }

    div[data-baseweb="select"] > div:hover {
        border-color: rgba(192, 226, 42, 0.28) !important;
    }

    div[data-baseweb="select"] span,
    div[data-baseweb="select"] input,
    div[data-baseweb="select"] svg {
        color: var(--text-strong) !important;
        fill: var(--text-strong) !important;
    }

    div[data-baseweb="popover"],
    div[data-baseweb="popover"] * {
        color: var(--text-strong) !important;
    }

    div[data-baseweb="popover"] > div,
    [data-baseweb="select-dropdown"],
    [data-baseweb="select-dropdown"] > div,
    [data-baseweb="select-dropdown"] > div > div,
    [data-baseweb="menu"],
    ul[role="listbox"],
    div[role="listbox"],
    div[role="listbox"] > div,
    div[role="listbox"] > div > div,
    [data-baseweb="menu"] ul {
        background: var(--dropdown-bg) !important;
        border: 1px solid var(--dropdown-border) !important;
        border-radius: 14px !important;
        box-shadow: 0 18px 36px rgba(0, 0, 0, 0.32) !important;
    }

    ul[role="listbox"] li,
    ul[role="listbox"] li *,
    div[role="listbox"] [role="option"],
    div[role="listbox"] [role="option"] *,
    [data-baseweb="menu"] li,
    [data-baseweb="menu"] li *,
    [data-baseweb="menu"] div,
    [data-baseweb="menu"] span {
        color: var(--text-strong) !important;
    }

    ul[role="listbox"] li,
    div[role="listbox"] [role="option"],
    [data-baseweb="menu"] li {
        background: transparent !important;
        border-radius: 10px !important;
        margin: 0.15rem 0.25rem !important;
    }

    ul[role="listbox"] li:hover,
    ul[role="listbox"] li[aria-selected="true"],
    div[role="listbox"] [role="option"]:hover,
    div[role="listbox"] [role="option"][aria-selected="true"],
    div[role="listbox"] [role="option"][aria-current="true"],
    [data-baseweb="menu"] li:hover,
    [data-baseweb="menu"] li[aria-selected="true"],
    [data-baseweb="menu"] li[aria-current="true"] {
        background: var(--dropdown-bg-hover) !important;
        color: var(--text-strong) !important;
    }

    ul[role="listbox"] li[aria-selected="true"] *,
    div[role="listbox"] [role="option"][aria-selected="true"] *,
    div[role="listbox"] [role="option"][aria-current="true"] *,
    [data-baseweb="menu"] li[aria-selected="true"] *,
    [data-baseweb="menu"] li[aria-current="true"] * {
        color: var(--text-strong) !important;
    }

    [data-baseweb="select-dropdown"] input,
    [data-baseweb="popover"] input,
    [data-baseweb="select-dropdown"] input::placeholder,
    [data-baseweb="popover"] input::placeholder {
        color: var(--text-strong) !important;
        opacity: 1 !important;
    }

    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 18px !important;
        border: 1px solid rgba(255, 255, 255, 0.1) !important;
        background: rgba(255, 255, 255, 0.028) !important;
        box-shadow: var(--shadow);
    }

    .stTabs [data-baseweb="tab-list"] {
        gap: 0.45rem;
        background: rgba(255,255,255,0.035);
        padding: 0.35rem;
        border-radius: 16px;
    }

    .stTabs [data-baseweb="tab"] {
        border-radius: 12px;
        color: var(--text-muted);
        font-weight: 600;
        padding: 0.55rem 0.9rem;
    }

    .stTabs [aria-selected="true"] {
        background: linear-gradient(135deg, var(--primary), var(--accent));
        color: var(--text-on-light) !important;
        box-shadow: 0 8px 20px rgba(192, 226, 42, 0.18);
    }

    .stTabs [aria-selected="true"] * {
        color: var(--text-on-light) !important;
    }

    details[data-testid="stExpander"] {
        border: 1px solid var(--border);
        border-radius: 16px;
        background: rgba(255,255,255,0.03);
        overflow: hidden;
    }

    details[data-testid="stExpander"] summary {
        padding: 0.35rem 0.2rem;
        background: rgba(255,255,255,0.035);
    }

    details[data-testid="stExpander"] summary,
    details[data-testid="stExpander"] summary * {
        color: var(--text-strong) !important;
    }

    details[data-testid="stExpander"][open] summary {
        background: rgba(255,255,255,0.055);
    }

    .spg-table-wrap {
        overflow-x: auto;
    }

    .spg-table {
        width: 100%;
        border-collapse: collapse;
        overflow: hidden;
        border-radius: 14px;
        background: rgba(255,255,255,0.04);
    }

    .spg-table thead tr {
        background: rgba(255,255,255,0.06);
    }

    .spg-table th, .spg-table td {
        padding: 0.72rem 0.85rem;
        border-bottom: 1px solid rgba(255,255,255,0.08);
        text-align: left;
        font-size: 0.9rem;
        color: var(--text-body);
    }

    .spg-table th {
        color: var(--text-strong);
    }

    [data-testid="stCaptionContainer"],
    .stCaption,
    .stCaption p,
    label,
    .stMarkdown p,
    .stMarkdown li,
    .stMarkdown span,
    .stText,
    .st-emotion-cache-10trblm,
    .st-emotion-cache-16idsys p {
        color: var(--text-body);
    }

    [data-testid="stMetricLabel"] {
        color: var(--text-muted);
    }

    [data-testid="stMetricValue"] {
        color: var(--text-strong);
    }

    input::placeholder,
    textarea::placeholder,
    [data-baseweb="input"] input::placeholder,
    [data-baseweb="base-input"] input::placeholder,
    [data-baseweb="textarea"] textarea::placeholder {
        color: rgba(236, 241, 247, 0.9) !important;
        opacity: 1 !important;
    }

    [data-baseweb="popover"] input,
    [data-baseweb="popover"] textarea,
    [data-baseweb="popover"] [data-baseweb="input"] input,
    [data-baseweb="popover"] [data-baseweb="base-input"] input {
        color: var(--text-strong) !important;
    }

    [data-baseweb="popover"] input::placeholder,
    [data-baseweb="popover"] textarea::placeholder,
    [data-baseweb="popover"] [data-baseweb="input"] input::placeholder,
    [data-baseweb="popover"] [data-baseweb="base-input"] input::placeholder {
        color: var(--text-soft) !important;
        opacity: 1 !important;
    }

    [data-baseweb="popover"] [data-baseweb="input"] > div,
    [data-baseweb="popover"] [data-baseweb="base-input"],
    [data-baseweb="popover"] [data-baseweb="textarea"] {
        background: rgba(255, 255, 255, 0.06) !important;
        border: 1px solid rgba(255, 255, 255, 0.12) !important;
    }

    .spg-table tbody tr:hover {
        background: rgba(255,255,255,0.025);
    }

    #MainMenu {visibility: hidden;}
    footer {visibility: hidden;}
    header {visibility: hidden;}

    ::-webkit-scrollbar {
        width: 8px;
    }
    ::-webkit-scrollbar-track {
        background: var(--bg-dark);
    }
    ::-webkit-scrollbar-thumb {
        background: rgba(255, 255, 255, 0.1);
        border-radius: 10px;
    }
    ::-webkit-scrollbar-thumb:hover {
        background: var(--accent-warm);
    }

    .material-symbols-outlined {
        font-variation-settings: 'FILL' 0, 'wght' 400, 'GRAD' 0, 'opsz' 24;
    }
    
    .spg-auth-shell-flag {
        display: none !important;
    }

    .stApp:has(.spg-auth-shell-flag) {
        background:
            radial-gradient(circle at top left, rgba(192, 226, 42, 0.14), transparent 24%),
            radial-gradient(circle at top right, rgba(111, 227, 255, 0.12), transparent 22%),
            linear-gradient(180deg, #f7faf8 0%, #edf3f5 100%);
    }

    .stApp:has(.spg-auth-shell-flag) [data-testid="stAppViewBlockContainer"] {
        max-width: 1080px;
        padding-top: 2rem;
        padding-bottom: 2.35rem;
    }

    .stApp:has(.spg-auth-shell-flag) [data-testid="stVerticalBlockBorderWrapper"] {
        max-width: 33rem;
        margin-inline: auto;
        border-radius: 28px;
        background:
            linear-gradient(180deg, rgba(255, 255, 255, 0.98), rgba(247, 250, 252, 0.98));
        border: 1px solid rgba(17, 24, 39, 0.08);
        box-shadow: 0 24px 60px rgba(22, 33, 48, 0.12);
    }

    .spg-auth-brand-panel {
        position: relative;
        display: flex;
        flex-direction: column;
        justify-content: center;
        gap: 1rem;
        min-height: 28rem;
        padding: 2.4rem 2.2rem 2rem;
        border-radius: 32px;
        background:
            linear-gradient(180deg, rgba(255,255,255,0.98), rgba(244,248,250,0.98));
        border: 1px solid rgba(17, 24, 39, 0.08);
        box-shadow: 0 28px 80px rgba(22, 33, 48, 0.1);
        overflow: hidden;
        text-align: center;
    }

    .spg-auth-brand-orb {
        position: absolute;
        border-radius: 999px;
        filter: blur(18px);
        opacity: 0.9;
        pointer-events: none;
    }

    .spg-auth-brand-orb-a {
        width: 16rem;
        height: 16rem;
        left: -1rem;
        top: 0;
        background: radial-gradient(circle, color-mix(in srgb, var(--auth-accent, var(--primary)) 24%, white 76%), transparent 70%);
    }

    .spg-auth-brand-orb-b {
        width: 13rem;
        height: 13rem;
        right: 8%;
        bottom: 3rem;
        background: radial-gradient(circle, rgba(111, 227, 255, 0.18), transparent 70%);
    }

    .spg-auth-hero-badge {
        position: relative;
        z-index: 1;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 0.35rem;
        min-height: 2rem;
        margin: 0 auto;
        padding: 0.35rem 0.85rem;
        border-radius: 999px;
        background: color-mix(in srgb, var(--auth-accent, var(--primary)) 16%, white 84%);
        border: 1px solid color-mix(in srgb, var(--auth-accent, var(--primary)) 24%, #7b8794);
        color: #425120;
        font-size: 0.78rem;
        font-weight: 600;
        letter-spacing: 0.02em;
    }

    .spg-auth-logo-wrap {
        position: relative;
        width: min(78vw, 20rem);
        margin: 0.2rem auto 0.4rem;
        z-index: 1;
    }

    .spg-auth-logo-wrap::before {
        content: "";
        position: absolute;
        inset: 14% 10%;
        background:
            radial-gradient(circle at 50% 50%, rgba(192, 226, 42, 0.18), transparent 58%),
            radial-gradient(circle at 64% 38%, rgba(111, 227, 255, 0.16), transparent 44%);
        filter: blur(28px);
        transform: translateY(14px);
        z-index: 0;
    }

    .spg-auth-logo {
        position: relative;
        width: 100%;
        height: auto;
        display: block;
        margin: 0 auto;
        z-index: 1;
        filter:
            drop-shadow(0 18px 34px rgba(27, 39, 56, 0.16))
            drop-shadow(0 8px 20px rgba(192,226,42,0.1));
    }

    .spg-auth-copy {
        position: relative;
        z-index: 1;
        max-width: 42rem;
        margin: 0 auto;
        text-align: center;
    }

    .spg-auth-kicker {
        font-size: 0.76rem;
        letter-spacing: 0.18em;
        text-transform: uppercase;
        color: color-mix(in srgb, var(--auth-accent, var(--primary)) 42%, #64748b);
        margin-bottom: 0.6rem;
    }

    .spg-auth-title {
        margin: 0;
        color: #0f1720;
        font-size: clamp(2.4rem, 5vw, 4.2rem);
        line-height: 0.94;
        letter-spacing: -0.04em;
        max-width: 11ch;
        margin-inline: auto;
    }

    .spg-auth-subtitle {
        max-width: 36rem;
        margin: 0.9rem auto 0;
        font-size: 1.02rem;
        line-height: 1.65;
        color: #596579;
    }

    .spg-auth-pill-row {
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 0.6rem;
        margin-top: 1.15rem;
    }

    .spg-auth-pill {
        display: inline-flex;
        align-items: center;
        justify-content: center;
        min-height: 2rem;
        padding: 0.35rem 0.85rem;
        border-radius: 999px;
        border: 1px solid rgba(17, 24, 39, 0.08);
        background: rgba(255,255,255,0.78);
        color: #566275;
        font-size: 0.86rem;
    }

    .spg-auth-stat-grid {
        position: relative;
        z-index: 1;
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 0.85rem;
        margin-top: 0.1rem;
    }

    .spg-auth-stat-card {
        display: flex;
        flex-direction: column;
        gap: 0.35rem;
        padding: 1rem 0.95rem;
        border-radius: 20px;
        background: rgba(255,255,255,0.82);
        border: 1px solid rgba(17, 24, 39, 0.07);
        text-align: left;
        box-shadow: 0 12px 26px rgba(22, 33, 48, 0.06);
    }

    .spg-auth-stat-card strong {
        color: #0f1720;
        font-family: 'Outfit', sans-serif;
        font-size: 1rem;
    }

    .spg-auth-stat-card span {
        color: #5d687b;
        font-size: 0.88rem;
        line-height: 1.45;
    }

    .spg-auth-proof-strip {
        position: relative;
        z-index: 1;
        display: flex;
        flex-wrap: wrap;
        justify-content: center;
        gap: 0.85rem;
        color: #4b5668;
        font-size: 0.84rem;
        font-weight: 600;
    }

    .spg-auth-shell-note {
        position: relative;
        z-index: 1;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 0.45rem;
        margin: 0 auto;
        color: #5d687b;
        font-size: 0.84rem;
    }

    .spg-auth-shell-note-dot {
        width: 0.5rem;
        height: 0.5rem;
        border-radius: 999px;
        background: linear-gradient(135deg, var(--primary), #9ed938);
        box-shadow: 0 0 0 6px rgba(192, 226, 42, 0.14);
    }

    .spg-auth-anchor-copy {
        position: relative;
        z-index: 1;
        max-width: 34rem;
        margin: 0 auto;
        padding-top: 0.25rem;
    }

    .spg-auth-anchor-label {
        color: #0f1720;
        font-family: 'Outfit', sans-serif;
        font-size: 1.15rem;
        font-weight: 700;
        margin-bottom: 0.2rem;
    }

    .spg-auth-anchor-text {
        color: #647084;
        font-size: 0.93rem;
        line-height: 1.55;
    }

    .spg-auth-stage-gap {
        height: 1.35rem;
    }

    .spg-auth-card-head {
        margin-bottom: 1.1rem;
        text-align: left;
    }

    .spg-auth-card-title {
        font-family: 'Outfit', sans-serif;
        font-size: 1.32rem;
        font-weight: 700;
        color: #0f1720;
    }

    .spg-auth-card-caption {
        margin-top: 0.35rem;
        color: #65748a;
        font-size: 0.94rem;
        line-height: 1.5;
    }

    .stApp:has(.spg-auth-shell-flag) [data-testid="stWidgetLabel"] {
        text-align: left;
    }

    .stApp:has(.spg-auth-shell-flag) [data-testid="stForm"] {
        color: #1b2430;
        border: none;
        padding: 0;
        background: transparent;
    }

    .stApp:has(.spg-auth-shell-flag) [data-testid="stForm"] [data-testid="stWidgetLabel"] *,
    .stApp:has(.spg-auth-shell-flag) [data-testid="stForm"] label *,
    .stApp:has(.spg-auth-shell-flag) [data-testid="stForm"] .stCaption * {
        color: #18202a !important;
    }

    .stApp:has(.spg-auth-shell-flag) [data-testid="stTextInput"] > div,
    .stApp:has(.spg-auth-shell-flag) [data-baseweb="input"] > div,
    .stApp:has(.spg-auth-shell-flag) [data-baseweb="base-input"],
    .stApp:has(.spg-auth-shell-flag) [data-testid="stSelectbox"] [data-baseweb="select"] > div {
        background: rgba(247, 250, 252, 0.98) !important;
        border: 1px solid rgba(15, 23, 32, 0.12) !important;
        box-shadow: none !important;
    }

    .stApp:has(.spg-auth-shell-flag) [data-testid="stTextInput"] input,
    .stApp:has(.spg-auth-shell-flag) [data-baseweb="input"] input,
    .stApp:has(.spg-auth-shell-flag) [data-baseweb="base-input"] input,
    .stApp:has(.spg-auth-shell-flag) [data-testid="stSelectbox"] [data-baseweb="select"] input,
    .stApp:has(.spg-auth-shell-flag) [data-testid="stSelectbox"] [data-baseweb="select"] span,
    .stApp:has(.spg-auth-shell-flag) [data-testid="stSelectbox"] [data-baseweb="select"] div {
        color: #18202a !important;
        fill: #18202a !important;
    }

    .stApp:has(.spg-auth-shell-flag) input::placeholder,
    .stApp:has(.spg-auth-shell-flag) [data-baseweb="input"] input::placeholder,
    .stApp:has(.spg-auth-shell-flag) [data-baseweb="base-input"] input::placeholder {
        color: #8b96a8 !important;
    }

    .stApp:has(.spg-auth-shell-flag) [data-testid="stTextInput"]:focus-within > div,
    .stApp:has(.spg-auth-shell-flag) [data-baseweb="input"]:focus-within > div,
    .stApp:has(.spg-auth-shell-flag) [data-baseweb="base-input"]:focus-within,
    .stApp:has(.spg-auth-shell-flag) [data-testid="stSelectbox"]:focus-within > div > div {
        background: #ffffff !important;
        border-color: rgba(143, 173, 0, 0.34) !important;
        box-shadow: 0 0 0 3px rgba(192, 226, 42, 0.14) !important;
    }

    .stApp:has(.spg-auth-shell-flag) .stButton > button,
    .stApp:has(.spg-auth-shell-flag) div[data-testid="stFormSubmitButton"] > button {
        min-height: 3rem;
        border-radius: 14px;
    }

    .stApp:has(.spg-auth-shell-flag) div[data-testid="stFormSubmitButton"] > button {
        background: linear-gradient(135deg, #c0e22a, #9ed938) !important;
        color: #18202a !important;
        border: none !important;
        box-shadow: 0 14px 26px rgba(192, 226, 42, 0.22) !important;
        font-weight: 700 !important;
    }

    .stApp:has(.spg-auth-shell-flag) div[data-testid="stFormSubmitButton"] > button:hover {
        background: linear-gradient(135deg, #c9eb35, #a7e241) !important;
        box-shadow: 0 18px 30px rgba(192, 226, 42, 0.26) !important;
    }

    .stApp:has(.spg-auth-shell-flag) .stButton button[kind="secondary"] {
        background: rgba(255,255,255,0.88) !important;
        color: #18202a !important;
        border: 1px solid rgba(15, 23, 32, 0.1) !important;
        box-shadow: none !important;
    }

    .stApp:has(.spg-auth-shell-flag) .stButton button[kind="secondary"]:hover {
        background: #ffffff !important;
        border-color: rgba(143, 173, 0, 0.24) !important;
    }

    .spg-auth-brand-note {
        margin-top: 1rem;
        color: #5d687b;
        font-size: 0.9rem;
        text-align: center;
    }

    .spg-auth-brand-note code {
        color: #607217;
        background: rgba(192, 226, 42, 0.12);
        border: 1px solid rgba(143, 173, 0, 0.18);
        border-radius: 999px;
        padding: 0.2rem 0.5rem;
    }

    .spg-auth-footer {
        margin-top: 0.75rem;
        margin-bottom: 0.55rem;
        color: #65748a;
        font-size: 0.92rem;
        text-align: center;
    }

    [data-testid="stMetricDelta"] {
        font-size: 0.85rem;
    }

    [data-testid="stForm"] {
        color: var(--text-body);
    }

    .nav-active {
        color: var(--primary) !important;
    }

    @media (max-width: 900px) {
        .spg-visual-story {
            grid-template-columns: 1fr;
        }

        .spg-visual-story-media {
            justify-content: flex-start;
        }

        .spg-shell {
            flex-direction: column;
            align-items: flex-start;
        }

        [data-testid="stAppViewBlockContainer"] {
            padding-top: 1rem;
        }

        .stApp:has(.spg-auth-shell-flag) [data-testid="stAppViewBlockContainer"] {
            padding-top: 1rem;
            padding-bottom: 1.2rem;
        }

        .spg-auth-logo-wrap {
            width: min(82vw, 16rem);
        }

        .spg-auth-title {
            font-size: clamp(2rem, 9vw, 2.7rem);
            max-width: 12ch;
        }

        .spg-auth-subtitle {
            font-size: 0.95rem;
        }

        .spg-auth-brand-panel {
            min-height: auto;
            padding: 1.4rem 1rem 1.2rem;
            border-radius: 24px;
        }

        .spg-auth-stat-grid {
            grid-template-columns: 1fr;
        }

        .spg-auth-proof-strip {
            gap: 0.55rem;
        }

        .spg-auth-pill-row {
            gap: 0.45rem;
        }
    }
    </style>
    """
    style_html = style_html.replace("/* __SPG_ICON_RULES__ */", build_icon_css_rules())
    st.markdown(style_html, unsafe_allow_html=True)
