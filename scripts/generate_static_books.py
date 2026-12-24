#!/usr/bin/env python3
"""Regenerate static SEO pages (books/, categories/, authors/, catalog.html) and split sitemaps from data.js."""

import hashlib
import html
import json
import os
import re
from datetime import date
from urllib.parse import quote

BASE_URL = "https://theliberalartspress.github.io"
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_JS_PATH = os.path.join(ROOT_DIR, "data.js")


def load_static_data():
    with open(DATA_JS_PATH, "r", encoding="utf-8") as f:
        raw = f.read().strip()
    prefix = "window.STATIC_DATA"
    idx = raw.find("=")
    if idx == -1 or not raw.startswith(prefix):
        raise ValueError("Unexpected data.js format")
    json_str = raw[idx + 1 :].lstrip()
    data, _ = json.JSONDecoder().raw_decode(json_str)
    return data


def sha1_8(text: str) -> str:
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]


def clean_author_name(author: str) -> str:
    if not author:
        return "文史哲編輯部"
    s = re.sub(r"[\s\u3000]+", "", str(author))
    s = re.sub(r"(等著|編著|主編|譯注|校注|注譯|編譯|編|著|譯)$", "", s)
    return s or str(author).strip()


def normalize_drive_url(raw_url: str, width: int = 1000) -> str:
    s = str(raw_url or "").strip()
    if not s:
        return ""
    if s.startswith("data:image"):
        return s
    drive_id = None
    if "drive.google.com" in s or "googleusercontent.com" in s:
        m = (
            re.search(r"/file/d/([a-zA-Z0-9_-]+)", s)
            or re.search(r"/d/([a-zA-Z0-9_-]+)", s)
            or re.search(r"[?&]id=([a-zA-Z0-9_-]+)", s)
        )
        if m:
            drive_id = m.group(1)
    elif re.match(r"^[a-zA-Z0-9_-]{25,}$", s) and "/" not in s:
        drive_id = s
    if drive_id:
        return f"https://drive.google.com/thumbnail?id={drive_id}&sz=w{width}"
    return s


def cover_rel_path(book: dict) -> str:
    bid = str(book.get("id", "")).strip()
    cover = str(book.get("cover", "")).strip()
    local = str(book.get("localCover", "")).strip()
    if cover and (
        cover.startswith(("http://", "https://", "data:image"))
        or "drive.google.com" in cover
        or (re.match(r"^[a-zA-Z0-9_-]{25,}$", cover) and "/" not in cover)
    ):
        return normalize_drive_url(cover)
    if local:
        return local.lstrip("/")
    if cover:
        return cover.lstrip("/")
    return f"assets/covers/{bid}.webp"


def cover_abs_url(book: dict) -> str:
    rel = cover_rel_path(book)
    if rel.startswith("http"):
        return rel
    if rel.startswith("data:"):
        return f"{BASE_URL}/og-image.jpg"
    return f"{BASE_URL}/{rel}"


def esc(val) -> str:
    return html.escape("" if val is None else str(val), quote=True)


def safe_filename(bid: str) -> str:
    return re.sub(r'[\\/:*?"<>|]', "_", str(bid).strip())


def parse_iso_year(year_str: str) -> str:
    s = str(year_str or "").strip()
    if not s:
        return ""
    m4 = re.search(r"(19\d{2}|20\d{2})", s)
    if m4:
        return m4.group(1)
    m_roc = re.search(r"(\d{2,3})", s)
    if m_roc:
        val = int(m_roc.group(1))
        if 40 <= val <= 160:
            return str(1911 + val)
    return ""


def write_text(rel_path: str, content: str):
    full = os.path.join(ROOT_DIR, rel_path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)


def build_book_page(book: dict, cat_slug: str, author_slug: str, author_clean: str, author_count: int, related: list, same_author: list = None) -> str:
    bid = str(book.get("id", "")).strip()
    title = str(book.get("title", "")).strip()
    author_raw = str(book.get("author", "")).strip() or "文史哲編輯部"
    year = str(book.get("year", "")).strip()
    price = book.get("price", 0)
    try:
        price_num = int(float(price))
    except (TypeError, ValueError):
        price_num = 0
    isbn = str(book.get("isbn", "")).strip()
    cat = str(book.get("category", "")).strip() or "學術典籍"
    intro = str(book.get("intro", "")).strip()
    review = str(book.get("心得", "")).strip()
    stock = str(book.get("stock", "")).strip()
    in_stock = stock != "0" and stock != "已售罄"

    rel_cov = cover_rel_path(book)
    abs_cov = cover_abs_url(book)
    page_url = f"{BASE_URL}/books/{quote(safe_filename(bid))}.html"
    fallback_jpg = f"../assets/covers/{safe_filename(bid)}.jpg"
    img_src = rel_cov if rel_cov.startswith(("http", "data:")) else f"../{rel_cov}"

    desc_raw = f"《{title}》（{author_raw}）｜文史哲出版社・{cat}"
    if isbn:
        desc_raw += f"｜ISBN: {isbn}"
    desc_raw += f"｜定價 NT$ {price_num}。"
    if intro:
        desc_raw += intro[:120]

    pub_year = parse_iso_year(year)
    ld_graph = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "Book",
                "@id": f"{page_url}#book",
                "name": title,
                "url": page_url,
                "author": {
                    "@type": "Person",
                    "name": author_clean,
                    "url": f"{BASE_URL}/authors/{author_slug}.html",
                },
                "publisher": {
                    "@type": "Organization",
                    "name": "文史哲出版社有限公司",
                    "url": f"{BASE_URL}/",
                },
                "inLanguage": "zh-Hant",
                "bookFormat": "https://schema.org/Paperback",
                "image": abs_cov,
                "description": intro or desc_raw,
                "genre": cat,
                **({"datePublished": pub_year} if pub_year else {}),
                "offers": {
                    "@type": "Offer",
                    "price": str(price_num),
                    "priceCurrency": "TWD",
                    "availability": "https://schema.org/InStock" if in_stock else "https://schema.org/OutOfStock",
                    "url": page_url,
                },
                **({"isbn": isbn} if isbn else {}),
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "文史哲首頁", "item": f"{BASE_URL}/"},
                    {"@type": "ListItem", "position": 2, "name": "全館圖書總目錄", "item": f"{BASE_URL}/catalog.html"},
                    {"@type": "ListItem", "position": 3, "name": title, "item": page_url},
                ],
            },
        ],
    }

    same_author = same_author or []
    author_cards = "".join(
        f'<a href="{quote(safe_filename(str(ab.get("id", ""))))}.html" class="rel-card">'
        f'<div class="rel-title">{esc(ab.get("title", ""))}</div>'
        f'<div class="rel-meta">{esc(ab.get("category", "") or cat)} · NT$ {esc(ab.get("price", 0))}</div></a>'
        for ab in same_author
    )
    same_author_html = (
        f'<details class="related-box" open><summary><span>👤 同作者〈{esc(author_clean)}〉其他代表作 ({len(same_author)}本 / 全館共{author_count}冊)</span>'
        f'<span class="exp-txt">收合 ▾</span></summary><div class="rel-grid">{author_cards}</div>'
        f'<div style="margin-top:10px;text-align:right;font-size:12px;"><a href="../authors/{author_slug}.html" style="color:#e09f4c;text-decoration:none;font-weight:600;">查看 {esc(author_clean)} 全館 {author_count} 冊完整書單 →</a></div></details>'
        if same_author
        else ""
    )

    rel_cards = "".join(
        f'<a href="{quote(safe_filename(str(rb.get("id", ""))))}.html" class="rel-card">'
        f'<div class="rel-title">{esc(rb.get("title", ""))}</div>'
        f'<div class="rel-meta">{esc(rb.get("author", ""))} · NT$ {esc(rb.get("price", 0))}</div></a>'
        for rb in related
    )
    same_cat_html = (
        f'<details class="related-box" open><summary><span>📖 同書系〈{esc(cat)}〉其他精選典籍 ({len(related)}本)</span>'
        f'<span class="exp-txt">收合 ▾</span></summary><div class="rel-grid">{rel_cards}</div>'
        f'<div style="margin-top:10px;text-align:right;font-size:12px;"><a href="../categories/{cat_slug}.html" style="color:#e09f4c;text-decoration:none;font-weight:600;">瀏覽〈{esc(cat)}〉全部書目 →</a></div></details>'
        if related
        else ""
    )
    related_html = same_author_html + same_cat_html

    review_html = (
        f'<div class="inset-box review-box"><div class="box-title">✦ 讀後心得與學術評析：</div><p>{esc(review)}</p></div>'
        if review
        else ""
    )

    cite_text = f"{author_clean}。《{title}》。台北：文史哲出版社，{year}。".replace("'", "\\'")
    q_title = quote(title)
    q_author = quote(author_clean)
    q_page = quote(page_url, safe=":")

    return f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
<!-- Google Tag Manager -->
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}dataLayer.push({{'gtm.start':new Date().getTime(),event:'gtm.js'}});</script>
<script async src="https://www.googletagmanager.com/gtm.js?id=GTM-TX6K56FD"></script>
<!-- End Google Tag Manager -->
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>《{esc(title)}》- {esc(author_raw)}｜文史哲出版社</title>
<meta name="description" content="{esc(desc_raw)}">
<meta name="keywords" content="{esc(title)}, {esc(author_clean)}, {esc(isbn)}, {esc(cat)}, 文史哲出版社">
<meta name="robots" content="index, follow, max-image-preview:large, max-snippet:-1">
<link rel="icon" type="image/png" href="../mobao_avatar.png">
<link rel="canonical" href="{esc(page_url)}">
<meta property="og:type" content="book">
<meta property="og:title" content="《{esc(title)}》- {esc(author_raw)}｜文史哲出版社">
<meta property="og:description" content="{esc(intro[:200] if intro else desc_raw)}">
<meta property="og:url" content="{esc(page_url)}">
<meta property="og:image" content="{esc(abs_cov)}">
<meta property="og:site_name" content="文史哲出版社">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="《{esc(title)}》｜文史哲出版社">
<meta name="twitter:description" content="{esc(intro[:160] if intro else desc_raw)}">
<meta name="twitter:image" content="{esc(abs_cov)}">
<meta name="citation_title" content="{esc(title)}">
<meta name="citation_author" content="{esc(author_clean)}">
<meta name="citation_publisher" content="文史哲出版社有限公司">
<meta name="citation_language" content="zh-TW">
{f'<meta name="citation_isbn" content="{esc(isbn)}">' if isbn else ''}
<script type="application/ld+json">{json.dumps(ld_graph, ensure_ascii=False)}</script>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{min-height:100vh;background:radial-gradient(circle at top,#2a2119 0%,#120e0b 75%);color:#efe7dc;font-family:-apple-system,BlinkMacSystemFont,"Noto Sans TC","Microsoft JhengHei",sans-serif;line-height:1.65;padding:24px 16px}}
.wrap{{max-width:860px;margin:0 auto}}
.modal{{background:#1c1713;border:1px solid #352b22;border-radius:16px;box-shadow:0 24px 60px rgba(0,0,0,.65);overflow:hidden}}
.modal-head{{display:flex;justify-content:space-between;align-items:center;padding:14px 22px;border-bottom:1px solid #2e251e;background:#201a15}}
.head-title{{display:flex;align-items:center;gap:8px;color:#e09f4c;font-weight:700;font-size:15px}}
.head-actions{{display:flex;align-items:center;gap:14px;font-size:13px}}
.head-actions a{{color:#b9ab9b;text-decoration:none}}
.head-actions a:hover{{color:#f5efe6}}
.modal-body{{padding:24px;display:flex;gap:24px}}
.cover-col{{flex:0 0 230px}}
.cover-frame{{background:#14100d;border:1px solid #352b22;border-radius:12px;padding:12px;text-align:center}}
.cover-frame img{{width:100%;max-width:206px;border-radius:6px;display:block;margin:0 auto;box-shadow:0 8px 20px rgba(0,0,0,.45)}}
.info-col{{flex:1;min-width:0}}
h1{{font-family:"Noto Serif TC","PMingLiU",Georgia,serif;font-size:24px;color:#f7f1e8;line-height:1.35;margin-bottom:14px}}
.meta-grid{{display:grid;grid-template-columns:1fr 1fr;gap:10px 18px;padding-bottom:14px;margin-bottom:14px;border-bottom:1px solid #2e251e;font-size:13.5px}}
.meta-row{{display:flex;align-items:center;gap:6px;flex-wrap:wrap;color:#b7aa9b}}
.meta-val{{color:#efe7dc}}
.pill-author{{display:inline-flex;align-items:center;gap:4px;background:#202b3c;color:#93c5fd;border:1px solid #2e405b;padding:2px 10px;border-radius:999px;font-size:12px;text-decoration:none}}
.pill-author:hover{{background:#28364c}}
.pill-cat{{display:inline-block;background:#203044;color:#cbd5e1;border:1px solid #334a66;padding:2px 10px;border-radius:999px;font-size:12px;text-decoration:none}}
.pill-cat:hover{{border-color:#e09f4c;color:#fff}}
.price{{color:#e04f3e;font-size:20px;font-weight:700}}
.mono{{font-family:ui-monospace,SFMono-Regular,Consolas,monospace;color:#dcd2c6}}
.inset-box{{background:#14100d;border:1px solid #2d241d;border-radius:10px;padding:13px 15px;margin-bottom:12px}}
.box-title{{font-size:12.5px;color:#b9ab9b;margin-bottom:6px;font-weight:600}}
.inset-box p{{font-size:13.5px;color:#dcd2c6;white-space:pre-line;line-height:1.75}}
.review-box .box-title{{color:#e09f4c}}
.review-box p{{font-family:"Noto Serif TC",Georgia,serif;font-style:italic;color:#cfc3b4}}
.kb-box{{background:#14100d;border:1px solid #2d241d;border-radius:10px;padding:12px 15px}}
.kb-links{{display:flex;flex-wrap:wrap;gap:7px;margin-top:8px}}
.kb-btn{{display:inline-flex;align-items:center;gap:4px;background:#f1f5f9;color:#1e293b;padding:4px 10px;border-radius:999px;font-size:12px;font-weight:600;text-decoration:none}}
.kb-btn.dark{{background:#241d18;color:#e5dacb;border:1px solid #3d3127}}
.kb-btn:hover{{opacity:.9}}
.related-box{{margin:0 24px 14px;background:#14100d;border:1px solid #2d241d;border-radius:10px;padding:10px 14px}}
.related-box summary{{display:flex;justify-content:space-between;align-items:center;cursor:pointer;font-size:13px;color:#e09f4c;font-weight:600;list-style:none}}
.related-box summary::-webkit-details-marker{{display:none}}
.exp-txt{{font-size:12px;color:#b7aa9b}}
.rel-grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(175px,1fr));gap:10px;margin-top:12px}}
.rel-card{{display:block;background:#1c1713;border:1px solid #352b22;border-radius:8px;padding:10px;text-decoration:none}}
.rel-card:hover{{border-color:#e09f4c}}
.rel-title{{font-size:13px;font-weight:600;color:#f5efe6;margin-bottom:4px}}
.rel-meta{{font-size:11.5px;color:#a89b8c}}
.share-bar{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;padding:12px 24px;border-top:1px solid #2e251e;font-size:12.5px;color:#a89b8c}}
.share-btns{{display:flex;gap:8px;flex-wrap:wrap}}
.s-btn{{display:inline-flex;align-items:center;gap:4px;padding:5px 11px;border-radius:999px;font-size:12px;font-weight:600;text-decoration:none;border:1px solid #3a2f26;background:#241d18;color:#e5dacb;cursor:pointer}}
.s-btn.line{{background:#06c755;border-color:#06c755;color:#fff}}
.s-btn.fb{{background:#1877f2;border-color:#1877f2;color:#fff}}
.cta-bar{{display:grid;grid-template-columns:1fr 1fr;gap:14px;padding:14px 24px 20px;border-top:1px solid #2e251e;background:#181310}}
.cta-sec{{display:flex;align-items:center;justify-content:center;gap:6px;padding:12px;border-radius:10px;border:1px solid #3e3228;background:#211a15;color:#e5dacb;text-decoration:none;font-size:14px;font-weight:600}}
.cta-sec:hover{{border-color:#e09f4c;color:#f6c987}}
.cta-pri{{display:flex;align-items:center;justify-content:center;gap:8px;padding:12px;border-radius:10px;background:#e09f4c;color:#1c140d;text-decoration:none;font-size:15px;font-weight:700}}
.cta-pri:hover{{background:#eab065}}
.site-foot{{text-align:center;margin-top:18px;font-size:12px;color:#8e8072}}
.site-foot a{{color:#c7a477;text-decoration:none}}
@media(max-width:700px){{
  .modal-body{{flex-direction:column;padding:18px}}
  .cover-col{{flex:none}}
  .meta-grid{{grid-template-columns:1fr}}
  .cta-bar{{grid-template-columns:1fr}}
  .related-box{{margin:0 18px 14px}}
}}
@media (hover: hover) and (pointer: fine){{
  html,body,div,p,span,h1,h2,h3,h4,li,ul,ol,header,nav,main,footer,section,article{{cursor:url('../cursor_default.png?v=20261113_05') 1 0,auto !important}}
  a,button,summary,[role="button"],.s-btn,.kb-btn,.rel-card,.cta-sec,.cta-pri,.back-to-top-btn{{cursor:url('../cursor_pointer.png?v=20261113_05') 4 0,pointer !important}}
}}
.ink-ripple{{position:fixed;border-radius:50%;pointer-events:none;z-index:99997;width:56px;height:56px;transform:translate3d(-50%,-50%,0) scale(0);animation:inkRippleEffect .65s cubic-bezier(.1,.8,.3,1) forwards;background:radial-gradient(circle,rgba(245,194,122,.35) 0%,rgba(245,194,122,.1) 55%,transparent 75%);border:1px solid rgba(245,194,122,.45)}}
@keyframes inkRippleEffect{{0%{{transform:translate3d(-50%,-50%,0) scale(.1);opacity:.95}}60%{{opacity:.55}}100%{{transform:translate3d(-50%,-50%,0) scale(1);opacity:0}}}}
html.font-large{{font-size:114%}}
.back-to-top-btn{{position:fixed;right:16px;bottom:max(20px,env(safe-area-inset-bottom,20px));z-index:9990;width:46px;height:46px;border-radius:50%;background:linear-gradient(135deg,#C48E4D,#8C5A2B);color:#FFFDF8;border:2px solid #EAD1A3;box-shadow:0 8px 22px rgba(0,0,0,.38);display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1.05;opacity:0;pointer-events:none;transform:translateY(12px);transition:opacity .22s ease,transform .22s ease}}
.back-to-top-btn.show{{opacity:1;pointer-events:auto;transform:translateY(0)}}
.back-to-top-btn .top-arrow{{font-size:12px;font-weight:900}}
.back-to-top-btn .top-text{{font-size:9px;font-weight:900;letter-spacing:.8px}}
</style>
</head>
<body>
<div class="wrap">
  <article class="modal">
    <div class="modal-head">
      <div class="head-title">📖 圖書詳細資訊</div>
      <div class="head-actions">
        <a href="../catalog.html">📚 全館總目錄</a>
        <a href="/">✕ 返回首頁</a>
      </div>
    </div>
    <div class="modal-body">
      <div class="cover-col">
        <div class="cover-frame">
          <img src="{esc(img_src)}" alt="{esc(title)}" onerror="this.onerror=null;this.src='{esc(fallback_jpg)}';">
        </div>
      </div>
      <div class="info-col">
        <h1>{esc(title)}</h1>
        <div class="meta-grid">
          <div class="meta-row"><span>作者：</span><a class="pill-author" href="../authors/{author_slug}.html">👤 {esc(author_raw)} (全館{author_count}冊 ↗)</a></div>
          <div class="meta-row"><span>年份：</span><span class="meta-val">{esc(year)}</span></div>
          <div class="meta-row"><span>分類：</span><a class="pill-cat" href="../categories/{cat_slug}.html">{esc(cat)}</a></div>
          <div class="meta-row"><span>書碼：</span><span class="mono">{esc(bid)}</span></div>
          <div class="meta-row"><span>定價：</span><span class="price">NT$ {price_num}</span></div>
          <div class="meta-row"><span>ISBN：</span><span class="mono">{esc(isbn or '—')}</span></div>
        </div>
        <div class="inset-box">
          <div class="box-title">📖 書籍簡介：</div>
          <p>{esc(intro or desc_raw)}</p>
        </div>
        {review_html}
        <div class="kb-box">
          <div class="box-title">🏛 權威文獻與關聯知識庫：</div>
          <div class="kb-links">
            <a class="kb-btn" target="_blank" rel="noopener" href="https://zh.wikipedia.org/w/index.php?search={q_title}">🌐 維基百科（條目）</a>
            <a class="kb-btn" target="_blank" rel="noopener" href="https://zh.wikipedia.org/w/index.php?search={q_author}">👤 作者維基（{esc(author_clean)}）</a>
            <a class="kb-btn dark" href="../authors/{author_slug}.html">📚 本館收錄該學者著作 ({author_count}本)</a>
            <a class="kb-btn" target="_blank" rel="noopener" href="https://scholar.google.com/scholar?q={q_title}">🎓 Google 學術搜尋</a>
            <a class="kb-btn dark" target="_blank" rel="noopener" href="https://aleweb.ncl.edu.tw/F/?func=find-b&amp;find_code=WRD&amp;request={q_title}">🏛 國家圖書館館藏</a>
            <a class="kb-btn" target="_blank" rel="noopener" href="https://www.google.com/search?tbm=bks&amp;q={q_title}">📖 Google 圖書</a>
          </div>
        </div>
      </div>
    </div>
    {related_html}
    <div class="share-bar">
      <span>🔗 分享此書：</span>
      <div class="share-btns">
        <button type="button" class="s-btn" id="wishBtn" onclick="toggleWish(this)">♡ 收藏</button>
        <button type="button" class="s-btn" onclick="copyText('{cite_text}',this)">🎓 論文引用</button>
        <button type="button" class="s-btn" onclick="copyText('{esc(page_url)}',this)">🔗 複製連結</button>
        <a class="s-btn line" target="_blank" rel="noopener" href="https://social-plugins.line.me/lineit/share?url={q_page}">💬 LINE</a>
        <a class="s-btn fb" target="_blank" rel="noopener" href="https://www.facebook.com/sharer/sharer.php?u={q_page}">📘 FB</a>
      </div>
    </div>
    <div class="cta-bar">
      <a href="/?book={quote(bid)}" class="cta-sec">💬 讀後心得交流</a>
      <a href="/?book={quote(bid)}&amp;add=1" class="cta-pri">🛒 一鍵加入書包</a>
    </div>
  </article>
  <footer class="site-foot">
    文史哲出版社有限公司 ｜ 創立於1971年 ｜ <a href="/">官方首頁</a> ｜ <a href="/about.html">關於我們</a> ｜ <a href="/contact.html">聯絡我們</a> ｜ <a href="/catalog.html">全館圖書總目錄</a> ｜ lapentw@gmail.com
  </footer>
</div>
<button type="button" id="backToTopBtn" class="back-to-top-btn" aria-label="回到頂部"><span class="top-arrow">▲</span><span class="top-text">TOP</span></button>
<script>
(function(){{
  try{{var ap=function(){{document.documentElement.classList.toggle('font-large',localStorage.getItem('lapen_font_large')==='true');}};ap();window.addEventListener('storage',ap);}}catch(_){{}}
  document.addEventListener('click',function(e){{var r=document.createElement('span');r.className='ink-ripple';r.style.left=e.clientX+'px';r.style.top=e.clientY+'px';document.body.appendChild(r);setTimeout(function(){{r.remove();}},680);}},{{passive:true}});
  var tb=document.getElementById('backToTopBtn');if(tb){{var tt=function(){{if((window.scrollY||document.documentElement.scrollTop||0)>200)tb.classList.add('show');else tb.classList.remove('show');}};tb.addEventListener('click',function(){{window.scrollTo({{top:0,behavior:'smooth'}});}});window.addEventListener('scroll',tt,{{passive:true}});tt();}}
}})();
function copyText(t,btn){{if(navigator.clipboard){{navigator.clipboard.writeText(t).then(function(){{var o=btn.textContent;btn.textContent='✓ 已複製';setTimeout(function(){{btn.textContent=o;}},1500);}});}}}}
function getBookMeta(){{
  var ld={{}};
  try{{var s=document.querySelector('script[type="application/ld+json"]');if(s){{var d=JSON.parse(s.textContent);ld=(d['@graph']&&d['@graph'][0])||d;}}}}catch(e){{}}
  var idMatch=location.pathname.match(/\\/([^\\/]+)\\.html$/);
  var bid=(idMatch?idMatch[1]:'');
  var title=ld.name||(document.querySelector('h1')&&document.querySelector('h1').textContent.trim())||'';
  var author=(ld.author&&ld.author.name)||'';
  var cat=ld.genre||'';
  var price=Number((ld.offers&&ld.offers.price)||0);
  var img=document.querySelector('.cover-frame img');
  var cover=img?img.getAttribute('src').replace(/^\\.\\.\\//,''):('assets/covers/'+bid+'.webp');
  return {{id:bid,title:title,author:author,category:cat,price:price,cover:cover,savedAt:Date.now()}};
}}
function updateWishBtn(){{
  var btn=document.getElementById('wishBtn');
  if(!btn)return;
  var meta=getBookMeta();
  var list=[];
  try{{list=JSON.parse(localStorage.getItem('lapen_wishlist')||'[]');}}catch(e){{}}
  var saved=list.some(function(x){{return String(x.id)===String(meta.id);}});
  btn.textContent=saved?'♥ 已收藏':'♡ 收藏';
  btn.style.background=saved?'#E11D48':'';
  btn.style.color=saved?'#FFFFFF':'';
  btn.style.borderColor=saved?'#E11D48':'';
}}
function toggleWish(btn){{
  var meta=getBookMeta();
  if(!meta.id)return;
  var list=[];
  try{{list=JSON.parse(localStorage.getItem('lapen_wishlist')||'[]');}}catch(e){{}}
  var idx=list.findIndex(function(x){{return String(x.id)===String(meta.id);}});
  if(idx>=0){{list.splice(idx,1);}}else{{list.unshift(meta);}}
  try{{localStorage.setItem('lapen_wishlist',JSON.stringify(list));}}catch(e){{}}
  updateWishBtn();
}}
document.addEventListener('DOMContentLoaded',updateWishBtn);
</script>
</body>
</html>"""


def build_collection_page(kind: str, name: str, slug: str, items: list) -> str:
    is_cat = kind == "category"
    folder = "categories" if is_cat else "authors"
    page_url = f"{BASE_URL}/{folder}/{slug}.html"
    sample_titles = "、".join(str(b.get("title", "")) for b in items[:4])
    count = len(items)
    if is_cat:
        title = f"〈{name}〉書系全集（共 {count} 冊）｜文史哲出版社"
        desc = f"文史哲出版社〈{name}〉書系共收錄 {count} 冊學術典籍，包含《{sample_titles}》等專業著作。"
        h1 = f"〈{name}〉"
        sub = f"本系列共收錄 <strong style=\"color:#e09f4c\">{count}</strong> 冊專業學術典籍"
        cta_href = f"/?category={quote(name)}"
        cta_txt = "🔍 在主站開啟此書系篩選"
        parent_name = "全館書系總覽"
        brand = "📚 文史哲出版社｜書系典藏"
    else:
        title = f"{name} 著作全集（共 {count} 冊）｜文史哲出版社"
        desc = f"文史哲出版社〈{name}〉學者著作專頁，全館共收錄 {count} 冊學術典籍，包含《{sample_titles}》等。"
        h1 = name
        sub = f"本館共收錄 <strong style=\"color:#e09f4c\">{count}</strong> 冊著作"
        cta_href = f"/?author={quote(name)}"
        cta_txt = "🔍 在主站搜尋此作者"
        parent_name = "學者作者名錄"
        brand = "👤 文史哲出版社｜學者專頁"

    cards = []
    for b in items:
        bid = str(b.get("id", "")).strip()
        sf = quote(safe_filename(bid))
        rel_cov = cover_rel_path(b)
        img_src = rel_cov if rel_cov.startswith(("http", "data:")) else f"../{rel_cov}"
        fb = f"../assets/covers/{safe_filename(bid)}.jpg"
        cards.append(
            f'<a class="b-card" href="../books/{sf}.html">'
            f'<div class="b-thumb"><img loading="lazy" src="{esc(img_src)}" alt="{esc(b.get("title", ""))}" onerror="this.onerror=null;this.src=\'{esc(fb)}\';"></div>'
            f'<div class="b-title">{esc(b.get("title", ""))}</div>'
            f'<div class="b-meta">{esc(b.get("author", ""))} · {esc(b.get("year", ""))}</div>'
            f'<div class="b-price">NT$ {esc(b.get("price", 0))}</div></a>'
        )

    ld = {
        "@context": "https://schema.org",
        "@graph": [
            {
                "@type": "CollectionPage" if is_cat else "ProfilePage",
                "@id": f"{page_url}#{'collection' if is_cat else 'profile'}",
                "name": f"{name}｜文史哲出版社",
                "url": page_url,
                "description": desc,
                **({"numberOfItems": count} if is_cat else {"mainEntity": {"@type": "Person", "name": name}}),
            },
            {
                "@type": "BreadcrumbList",
                "itemListElement": [
                    {"@type": "ListItem", "position": 1, "name": "文史哲首頁", "item": f"{BASE_URL}/"},
                    {"@type": "ListItem", "position": 2, "name": parent_name, "item": f"{BASE_URL}/categories.html" if is_cat else f"{BASE_URL}/authors.html"},
                    {"@type": "ListItem", "position": 3, "name": name, "item": page_url},
                ],
            },
        ],
    }

    return f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
<!-- Google Tag Manager -->
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}dataLayer.push({{'gtm.start':new Date().getTime(),event:'gtm.js'}});</script>
<script async src="https://www.googletagmanager.com/gtm.js?id=GTM-TX6K56FD"></script>
<!-- End Google Tag Manager -->
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="index, follow, max-image-preview:large">
<link rel="icon" type="image/png" href="../mobao_avatar.png">
<link rel="canonical" href="{esc(page_url)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(page_url)}">
<meta property="og:image" content="{BASE_URL}/og-image.jpg">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{min-height:100vh;background:radial-gradient(circle at top,#2a2119 0%,#120e0b 75%);color:#efe7dc;font-family:-apple-system,BlinkMacSystemFont,"Noto Sans TC","Microsoft JhengHei",sans-serif;line-height:1.6;padding:20px 16px}}
.wrap{{max-width:1080px;margin:0 auto}}
.topbar{{display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:12px;padding:14px 20px;background:#1c1713;border:1px solid #352b22;border-radius:14px;margin-bottom:18px}}
.brand{{color:#e09f4c;font-weight:700;text-decoration:none;font-size:15px}}
.nav a{{color:#b9ab9b;text-decoration:none;font-size:13px;margin-left:14px}}
.nav a:hover{{color:#f5efe6}}
.hero{{background:#1c1713;border:1px solid #352b22;border-radius:16px;padding:24px;margin-bottom:20px;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:16px}}
.hero h1{{font-family:"Noto Serif TC",Georgia,serif;font-size:26px;color:#f7f1e8;margin-bottom:6px}}
.hero p{{font-size:13.5px;color:#b7aa9b}}
.cta{{display:inline-block;background:#e09f4c;color:#1c140d;padding:10px 18px;border-radius:10px;text-decoration:none;font-weight:700;font-size:13.5px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(175px,1fr));gap:14px}}
.b-card{{display:flex;flex-direction:column;background:#1c1713;border:1px solid #352b22;border-radius:12px;padding:12px;text-decoration:none;color:inherit}}
.b-card:hover{{border-color:#e09f4c}}
.b-thumb{{aspect-ratio:3/4;background:#14100d;border-radius:8px;overflow:hidden;display:flex;align-items:center;justify-content:center;margin-bottom:10px}}
.b-thumb img{{width:100%;height:100%;object-fit:contain}}
.b-title{{font-size:14px;font-weight:600;color:#f5efe6;margin-bottom:4px;line-height:1.4}}
.b-meta{{font-size:12px;color:#a89b8c;margin-bottom:6px}}
.b-price{{margin-top:auto;font-size:14px;font-weight:700;color:#e04f3e}}
footer{{text-align:center;margin-top:26px;font-size:12px;color:#8e8072}}
footer a{{color:#c7a477;text-decoration:none}}
@media (hover: hover) and (pointer: fine){{
  html,body,div,p,span,h1,h2,h3,h4,li,ul,ol,header,nav,main,footer,section,article{{cursor:url('../cursor_default.png?v=20261113_05') 1 0,auto !important}}
  a,button,[role="button"],.b-card,.cta,.back-to-top-btn{{cursor:url('../cursor_pointer.png?v=20261113_05') 4 0,pointer !important}}
}}
.ink-ripple{{position:fixed;border-radius:50%;pointer-events:none;z-index:99997;width:56px;height:56px;transform:translate3d(-50%,-50%,0) scale(0);animation:inkRippleEffect .65s cubic-bezier(.1,.8,.3,1) forwards;background:radial-gradient(circle,rgba(245,194,122,.35) 0%,rgba(245,194,122,.1) 55%,transparent 75%);border:1px solid rgba(245,194,122,.45)}}
@keyframes inkRippleEffect{{0%{{transform:translate3d(-50%,-50%,0) scale(.1);opacity:.95}}60%{{opacity:.55}}100%{{transform:translate3d(-50%,-50%,0) scale(1);opacity:0}}}}
html.font-large{{font-size:114%}}
.back-to-top-btn{{position:fixed;right:16px;bottom:max(20px,env(safe-area-inset-bottom,20px));z-index:9990;width:46px;height:46px;border-radius:50%;background:linear-gradient(135deg,#C48E4D,#8C5A2B);color:#FFFDF8;border:2px solid #EAD1A3;box-shadow:0 8px 22px rgba(0,0,0,.38);display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1.05;opacity:0;pointer-events:none;transform:translateY(12px);transition:opacity .22s ease,transform .22s ease}}
.back-to-top-btn.show{{opacity:1;pointer-events:auto;transform:translateY(0)}}
.back-to-top-btn .top-arrow{{font-size:12px;font-weight:900}}
.back-to-top-btn .top-text{{font-size:9px;font-weight:900;letter-spacing:.8px}}
</style>
</head>
<body>
<div class="wrap">
  <header class="topbar">
    <a class="brand" href="/">{brand}</a>
    <nav class="nav">
      <a href="{"/categories.html" if is_cat else "/authors.html"}">{parent_name}</a>
      <a href="/catalog.html">全館總目錄</a>
      <a href="/about.html">關於我們</a>
      <a href="/contact.html">聯絡我們</a>
      <a href="/">返回首頁</a>
    </nav>
  </header>
  <section class="hero">
    <div>
      <h1>{esc(h1)}</h1>
      <p>{sub}</p>
    </div>
    <a class="cta" href="{cta_href}">{cta_txt}</a>
  </section>
  <main class="grid">{''.join(cards)}</main>
  <footer>文史哲出版社有限公司 ｜ <a href="/">官方首頁</a> ｜ <a href="/about.html">關於我們</a> ｜ <a href="/contact.html">聯絡我們</a> ｜ <a href="/catalog.html">全館圖書總目錄</a></footer>
</div>
<button type="button" id="backToTopBtn" class="back-to-top-btn" aria-label="回到頂部"><span class="top-arrow">▲</span><span class="top-text">TOP</span></button>
<script>
(function(){{
  try{{var ap=function(){{document.documentElement.classList.toggle('font-large',localStorage.getItem('lapen_font_large')==='true');}};ap();window.addEventListener('storage',ap);}}catch(_){{}}
  document.addEventListener('click',function(e){{var r=document.createElement('span');r.className='ink-ripple';r.style.left=e.clientX+'px';r.style.top=e.clientY+'px';document.body.appendChild(r);setTimeout(function(){{r.remove();}},680);}},{{passive:true}});
  var tb=document.getElementById('backToTopBtn');if(tb){{var tt=function(){{if((window.scrollY||document.documentElement.scrollTop||0)>200)tb.classList.add('show');else tb.classList.remove('show');}};tb.addEventListener('click',function(){{window.scrollTo({{top:0,behavior:'smooth'}});}});window.addEventListener('scroll',tt,{{passive:true}});tt();}}
}})();
</script>
</body>
</html>"""


def build_index_page(kind: str, groups: list, total_books: int) -> str:
    is_cat = kind == "category"
    folder = "categories" if is_cat else "authors"
    asset_prefix = ""
    card_prefix = f"{folder}/"
    canon_url = f"{BASE_URL}/categories.html" if is_cat else f"{BASE_URL}/authors.html"
    self_href = "/categories.html" if is_cat else "/authors.html"
    heading = f"全館書系分類總覽" if is_cat else f"學者作者名錄"
    sub = f"共 {len(groups)} 大經典書系・典藏 {total_books:,} 冊人文學術著作" if is_cat else f"匯聚 {len(groups):,} 位華文學界名師與文史作家・典藏 {total_books:,} 冊著作"
    title = f"全館書系分類總覽（共 {len(groups)} 系列）｜文史哲出版社" if is_cat else f"學者作者名錄（共 {len(groups)} 位）｜文史哲出版社"
    placeholder = "🔍 搜尋書系分類名稱…" if is_cat else "🔍 搜尋作者姓名…"
    cards = "".join(
        f'<a class="c-card" href="{card_prefix}{slug}.html"><div class="c-name">{esc(name)}</div><div class="c-cnt">{len(items)} 冊</div></a>'
        for name, slug, items in groups
    )
    return f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
<!-- Google Tag Manager -->
<script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}dataLayer.push({{'gtm.start':new Date().getTime(),event:'gtm.js'}});</script>
<script async src="https://www.googletagmanager.com/gtm.js?id=GTM-TX6K56FD"></script>
<!-- End Google Tag Manager -->
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
<title>{esc(title)}</title>
<meta name="description" content="文史哲出版社全館 {total_books} 冊學術典籍索引。">
<meta name="robots" content="index, follow">
<link rel="icon" type="image/png" href="{asset_prefix}mobao_avatar.png">
<link rel="canonical" href="{canon_url}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;600;700;900&family=Noto+Serif+TC:wght@700;900&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box;margin:0;padding:0}}
body{{min-height:100vh;background:#FAF6EF;color:#2D241E;font-family:"Noto Sans TC",-apple-system,BlinkMacSystemFont,"Microsoft JhengHei",sans-serif;line-height:1.65}}
@media (hover: hover) and (pointer: fine){{
  html,body,div,p,span,h1,h2,h3,h4,li,ul,ol,header,nav,main,footer,section,article{{cursor:url('{asset_prefix}cursor_default.png?v=20261113_05') 1 0,auto !important}}
  a,button,select,[role="button"],.c-card,.top-nav a,.back-to-top-btn{{cursor:url('{asset_prefix}cursor_pointer.png?v=20261113_05') 4 0,pointer !important}}
  input[type="text"],input[type="search"],textarea{{cursor:text !important}}
}}
.ink-ripple{{position:fixed;border-radius:50%;pointer-events:none;z-index:99997;width:56px;height:56px;transform:translate3d(-50%,-50%,0) scale(0);animation:inkRippleEffect .65s cubic-bezier(.1,.8,.3,1) forwards;background:radial-gradient(circle,rgba(140,90,43,.28) 0%,rgba(140,90,43,.08) 55%,transparent 75%);border:1px solid rgba(140,90,43,.35)}}
@keyframes inkRippleEffect{{0%{{transform:translate3d(-50%,-50%,0) scale(.1);opacity:.95}}60%{{opacity:.55}}100%{{transform:translate3d(-50%,-50%,0) scale(1);opacity:0}}}}
.site-header{{position:sticky;top:0;z-index:50;background:rgba(250,246,239,.94);backdrop-filter:blur(12px);border-bottom:1px solid #E5D9C8}}
.header-inner{{max-width:1080px;margin:0 auto;padding:10px 18px;display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}}
.brand-link{{display:inline-flex;align-items:center;gap:9px;color:#2C221E;text-decoration:none;font-weight:900;font-size:17px;letter-spacing:.08em;font-family:"Noto Serif TC",Georgia,serif}}
.brand-badge{{width:32px;height:32px;border-radius:9px;background:linear-gradient(135deg,#8B261E,#8C5A2B);color:#fff;display:inline-flex;align-items:center;justify-content:center;font-size:15px;font-weight:900}}
.top-nav{{display:flex;align-items:center;gap:6px;flex-wrap:wrap}}
.top-nav a{{padding:6px 12px;border-radius:999px;font-size:13px;font-weight:700;color:#3D3126;text-decoration:none;transition:background .2s,color .2s}}
.top-nav a:hover{{background:#F4EDE2;color:#8B261E}}
.top-nav a.active{{background:#8B261E;color:#fff}}
.hero{{position:relative;width:100%;min-height:330px;background:#F6EFE2 url('{asset_prefix}assets/authors_hero_clean.jpg?v=20261206_07') center/cover no-repeat;display:flex;align-items:center;justify-content:center;padding:44px 20px 58px;text-align:center;border-bottom:3px solid #D4AF6A;overflow:hidden;user-select:none}}
.hero-veil{{position:absolute;inset:0;background:radial-gradient(rgba(120,78,36,.16) 1px,transparent 1px),radial-gradient(ellipse 58% 72% at 50% 46%,rgba(255,251,243,.58) 0%,rgba(255,251,243,.22) 58%,rgba(255,251,243,0) 100%);background-size:22px 22px,100% 100%;pointer-events:none;z-index:1}}
.hero-spotlight{{pointer-events:none;position:absolute;inset:-20px;background:radial-gradient(circle 320px at var(--mouse-x,50%) var(--mouse-y,50%),rgba(140,90,43,.20),rgba(212,175,106,.08) 45%,transparent 72%);opacity:0;transition:opacity .3s ease;z-index:2}}
.hero:hover .hero-spotlight{{opacity:1}}
.hero-inner{{position:relative;z-index:3;max-width:820px;margin:0 auto;transition:transform .18s ease-out;will-change:transform}}
.hero-kicker{{display:inline-block;font-size:12px;font-weight:700;letter-spacing:2.4px;color:#6E471C;background:rgba(255,252,245,.88);border:1.5px solid rgba(196,152,86,.85);padding:4px 18px;border-radius:999px;margin-bottom:14px;box-shadow:0 3px 10px rgba(140,90,43,.14);transition:transform .25s ease-out}}
.hero h1{{font-family:"Noto Serif TC",Georgia,serif;font-size:clamp(30px,4.5vw,46px);font-weight:900;letter-spacing:5px;line-height:1.22;margin-bottom:10px;background:linear-gradient(135deg,#4B1310 0%,#7B1E1A 35%,#B87A35 50%,#7B1E1A 65%,#4B1310 100%);background-size:200% auto;background-position:50% 50%;-webkit-background-clip:text;background-clip:text;color:transparent;filter:drop-shadow(0 2px 10px rgba(255,250,240,.92));transition:background-position .2s ease-out,transform .2s ease-out}}
.hero-sub{{font-size:14.5px;font-weight:600;color:#3D2B1F;text-shadow:0 1px 8px rgba(255,252,245,.95);transition:transform .25s ease-out}}
.wrap{{max-width:1060px;margin:28px auto 64px;padding:0 18px}}
.idx-bar{{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;background:#fff;border:1px solid #E5D9C8;border-radius:14px;padding:12px 16px;margin-bottom:18px;box-shadow:0 4px 14px rgba(44,34,30,.05)}}
.idx-input{{flex:1;min-width:220px;max-width:440px;background:#FAF6EF;color:#2D241E;border:1.5px solid #DCCBB5;border-radius:999px;padding:9px 16px;font-size:14px;outline:none}}
.idx-input:focus{{border-color:#8C5A2B;background:#fff}}
.idx-cnt{{font-size:13px;color:#6E5F53;font-weight:600}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:12px}}
.c-card{{display:flex;justify-content:space-between;align-items:center;background:#fff;border:1px solid #E5D9C8;border-radius:12px;padding:14px 16px;text-decoration:none;color:#2D241E;box-shadow:0 3px 10px rgba(44,34,30,.04);transition:transform .18s,border-color .18s,box-shadow .18s}}
.c-card:hover{{transform:translateY(-2px);border-color:#8C5A2B;color:#8B261E;box-shadow:0 8px 20px rgba(140,90,43,.12)}}
.c-name{{font-weight:700;font-size:14.5px}}
.c-cnt{{font-size:12px;font-weight:700;color:#8B261E;background:#F4EDE2;padding:3px 10px;border-radius:999px;white-space:nowrap}}
.site-footer{{background:#1A1412;color:#D6CBC0;padding:24px 18px;font-size:13px;text-align:center}}
.site-footer a{{color:#E8C99B;text-decoration:none;margin:0 6px}}
.site-footer a:hover{{text-decoration:underline}}
.back-to-top-btn{{position:fixed;right:16px;bottom:max(20px,env(safe-area-inset-bottom,20px));z-index:9990;width:48px;height:48px;border-radius:50%;background:linear-gradient(135deg,#C48E4D,#8C5A2B);color:#FFFDF8;border:2px solid #EAD1A3;box-shadow:0 8px 22px rgba(44,28,14,.32);display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1.05;opacity:0;pointer-events:none;transform:translateY(12px);transition:opacity .22s ease,transform .22s ease,background .18s}}
.back-to-top-btn.show{{opacity:1;pointer-events:auto;transform:translateY(0)}}
.back-to-top-btn:hover{{background:linear-gradient(135deg,#8B261E,#6B1B15);transform:translateY(-2px)}}
.back-to-top-btn .top-arrow{{font-size:12px;font-weight:900}}
.back-to-top-btn .top-text{{font-size:9.5px;font-weight:900;letter-spacing:.8px}}
html.font-large{{font-size:114%}}
html.theme-eyecare body{{background:#16110E;color:#E8DEC9}}
html.theme-eyecare .site-header{{background:rgba(24,18,15,.94);border-bottom-color:#3F3228}}
html.theme-eyecare .brand-link,html.theme-eyecare .top-nav a{{color:#E8DEC9}}
html.theme-eyecare .top-nav a:hover{{background:#2A211B;color:#E8C99B}}
html.theme-eyecare .hero-veil{{background:radial-gradient(rgba(229,188,126,.14) 1px,transparent 1px),radial-gradient(ellipse 68% 82% at 50% 48%,rgba(24,18,15,.80) 0%,rgba(24,18,15,.62) 60%,rgba(24,18,15,.42) 100%);background-size:22px 22px,100% 100%}}
html.theme-eyecare .hero-kicker{{background:rgba(28,22,18,.88);color:#E8C99B;border-color:rgba(218,185,134,.55)}}
html.theme-eyecare .hero h1{{background:linear-gradient(135deg,#D9A86A 0%,#F5D5A3 50%,#C89352 100%);background-size:200% auto;-webkit-background-clip:text;background-clip:text;filter:drop-shadow(0 2px 10px rgba(0,0,0,.65))}}
html.theme-eyecare .hero-sub{{color:#EFE6D8;text-shadow:0 1px 8px rgba(0,0,0,.65)}}
html.theme-eyecare .idx-bar,html.theme-eyecare .c-card{{background:#211A15;border-color:#3F3228;color:#E8DEC9}}
html.theme-eyecare .idx-input{{background:#16110E;border-color:#4A3A2E;color:#FAF3E6}}
html.theme-eyecare .c-cnt{{background:#2E241D;color:#E8C99B}}
html.theme-eyecare .ink-ripple{{background:radial-gradient(circle,rgba(245,194,122,.35) 0%,rgba(245,194,122,.1) 55%,transparent 75%);border-color:rgba(245,194,122,.45)}}
</style>
</head>
<body>
<header class="site-header">
  <div class="header-inner">
    <a href="/" class="brand-link"><span class="brand-badge">文</span><span>文史哲出版社</span></a>
    <nav class="top-nav">
      <a href="/">官網首頁</a>
      <a href="/about.html">關於我們</a>
      <a href="/president.html">關於社長</a>
      <a href="/contact.html">聯絡我們</a>
      <a href="/authors_showcase.html">作者典藏館</a>
      <a href="/catalog.html">全館總目錄</a>
      <a href="{self_href}" class="active">{"書系總覽" if is_cat else "作者名錄"}</a>
    </nav>
  </div>
</header>
<section class="hero">
  <div class="hero-veil"></div>
  <div class="hero-spotlight"></div>
  <div class="hero-inner">
    <div class="hero-kicker">THE LIBERAL ARTS PRESS · SINCE 1971</div>
    <h1>{esc(heading)}</h1>
    <p class="hero-sub">{esc(sub)}</p>
  </div>
</section>
<div class="wrap">
  <div class="idx-bar"><input type="search" id="idxSearch" class="idx-input" placeholder="{esc(placeholder)}"><span id="idxCount" class="idx-cnt"></span></div>
  <main class="grid">{cards}</main>
</div>
<button type="button" id="backToTopBtn" class="back-to-top-btn" aria-label="回到頂部"><span class="top-arrow">▲</span><span class="top-text">TOP</span></button>
<footer class="site-footer">
  文史哲出版社有限公司（1971年創立）｜
  <a href="/">官網首頁</a> · <a href="/about.html">關於我們</a> · <a href="/president.html">關於社長</a> · <a href="/contact.html">聯絡我們</a> · <a href="/catalog.html">全館書目</a>
</footer>
<script>
(function(){{
  try{{var ap=function(){{document.documentElement.classList.toggle('theme-eyecare',localStorage.getItem('lapen_eyecare_theme')==='true');document.documentElement.classList.toggle('font-large',localStorage.getItem('lapen_font_large')==='true');}};ap();window.addEventListener('storage',ap);}}catch(_){{}}
  var inp=document.getElementById('idxSearch'),cnt=document.getElementById('idxCount');
  var cards=Array.prototype.slice.call(document.querySelectorAll('main.grid .c-card'));
  function norm(s){{return (s||'').toLowerCase().replace(/[\\s\\u3000]+/g,'').replace(/台/g,'臺');}}
  function run(){{
    var q=norm(inp?inp.value:''),shown=0;
    cards.forEach(function(c){{
      var n=c.querySelector('.c-name');
      var ok=!q||norm(n?n.textContent:c.textContent).indexOf(q)!==-1;
      c.style.display=ok?'':'none';
      if(ok)shown++;
    }});
    if(cnt)cnt.textContent='顯示 '+shown+' / '+cards.length+' 筆';
  }}
  if(inp)inp.addEventListener('input',run);
  run();
  var hero=document.querySelector('.hero'),spot=document.querySelector('.hero-spotlight'),inner=document.querySelector('.hero-inner'),kicker=document.querySelector('.hero-kicker'),h1=hero?hero.querySelector('h1'):null,sub=document.querySelector('.hero-sub');
  if(hero&&inner){{
    hero.addEventListener('mousemove',function(e){{
      var r=hero.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,nx=(x/r.width)*2-1,ny=(y/r.height)*2-1;
      if(spot){{spot.style.setProperty('--mouse-x',x+'px');spot.style.setProperty('--mouse-y',y+'px');}}
      inner.style.transform='perspective(1000px) rotateX('+(-ny*5).toFixed(2)+'deg) rotateY('+(nx*7).toFixed(2)+'deg) translateY(-2px)';
      if(kicker)kicker.style.transform='translateX('+(nx*6).toFixed(1)+'px) translateY('+(ny*4).toFixed(1)+'px)';
      if(h1){{h1.style.backgroundPosition=((nx+1)*50).toFixed(1)+'% '+((ny+1)*50).toFixed(1)+'%';h1.style.transform='translateX('+(nx*10).toFixed(1)+'px) translateY('+(ny*6).toFixed(1)+'px)';}}
      if(sub)sub.style.transform='translateX('+(nx*-5).toFixed(1)+'px) translateY('+(ny*-3).toFixed(1)+'px)';
    }});
    hero.addEventListener('mouseleave',function(){{
      inner.style.transform='perspective(1000px) rotateX(0deg) rotateY(0deg) translateY(0px)';
      if(kicker)kicker.style.transform='none';
      if(h1){{h1.style.backgroundPosition='50% 50%';h1.style.transform='none';}}
      if(sub)sub.style.transform='none';
    }});
  }}
  document.addEventListener('click',function(e){{
    var r=document.createElement('span');r.className='ink-ripple';r.style.left=e.clientX+'px';r.style.top=e.clientY+'px';
    document.body.appendChild(r);setTimeout(function(){{r.remove();}},680);
  }},{{passive:true}});
  var topBtn=document.getElementById('backToTopBtn');
  if(topBtn){{
    var toggleTop=function(){{if((window.scrollY||document.documentElement.scrollTop||0)>200)topBtn.classList.add('show');else topBtn.classList.remove('show');}};
    topBtn.addEventListener('click',function(){{window.scrollTo({{top:0,behavior:'smooth'}});}});
    window.addEventListener('scroll',toggleTop,{{passive:true}});
    toggleTop();
  }}
}})();
</script>
</body>
</html>"""


def build_catalog_html(cat_groups: list, total_books: int) -> str:
    pills = "".join(
        f'<a class="cat-pill" href="#cat-{slug}">{esc(name)} ({len(items)})</a>'
        for name, slug, items in cat_groups
    )
    sections = []
    for name, slug, items in cat_groups:
        rows = []
        for b in items:
            bid = str(b.get("id", "")).strip()
            sf = quote(safe_filename(bid))
            rows.append(
                f'<tr><td><span class="code-badge">{esc(bid)}</span></td>'
                f'<td><a class="book-link" href="books/{sf}.html">{esc(b.get("title", ""))}</a></td>'
                f'<td>{esc(b.get("author", ""))}</td>'
                f'<td>{esc(b.get("year", ""))}</td>'
                f'<td class="price">NT$ {esc(b.get("price", 0))}</td>'
                f'<td>{esc(b.get("isbn", "") or "—")}</td></tr>'
            )
        sections.append(
            f'<section class="category-section" id="cat-{slug}">'
            f'<h2 class="category-title"><span>{esc(name)}</span><span class="book-count">共 {len(items)} 冊</span></h2>'
            f'<table class="book-table"><thead><tr><th>書碼</th><th>書名</th><th>作者</th><th>出版年</th><th>定價</th><th>ISBN</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></section>'
        )

    return f"""<!DOCTYPE html>
<html lang="zh-TW">
<head>
  <!-- Google Tag Manager -->
  <script>window.dataLayer=window.dataLayer||[];function gtag(){{dataLayer.push(arguments);}}dataLayer.push({{'gtm.start':new Date().getTime(),event:'gtm.js'}});</script>
  <script async src="https://www.googletagmanager.com/gtm.js?id=GTM-TX6K56FD"></script>
  <!-- End Google Tag Manager -->
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, viewport-fit=cover">
  <title>文史哲出版社 全館圖書總目錄（{total_books}冊學術典籍目錄與單書專頁索引）</title>
  <meta name="description" content="文史哲出版社創立於1971年，全館{total_books}冊學術圖書完整總目錄、書碼、ISBN與官方定價檢索索引。">
  <link rel="icon" type="image/png" href="mobao_avatar.png">
  <link rel="canonical" href="{BASE_URL}/catalog.html">
  <meta name="robots" content="index, follow, max-snippet:-1, max-image-preview:large">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;600;700;900&family=Noto+Serif+TC:wght@700;900&display=swap" rel="stylesheet">
  <style>
    :root {{ --primary: #8B261E; --gold: #8C5A2B; --bg: #FAF6EF; --surface: #FFFFFF; --text: #2D241E; --sub: #66584C; --border: #E8DCCE; }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: "Noto Sans TC", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; background: var(--bg); color: var(--text); line-height: 1.65; }}
    @media (hover: hover) and (pointer: fine) {{
      html, body, div, p, span, h1, h2, h3, h4, table, tr, td, th, li, ul, ol, header, nav, main, footer, section, article {{ cursor: url('cursor_default.png?v=20261113_05') 1 0, auto !important; }}
      a, button, select, [role="button"], .cat-pill, .book-link, .back-to-top-btn {{ cursor: url('cursor_pointer.png?v=20261113_05') 4 0, pointer !important; }}
      input[type="text"], input[type="search"], textarea {{ cursor: text !important; }}
    }}
    .ink-ripple {{ position: fixed; border-radius: 50%; pointer-events: none; z-index: 99997; width: 56px; height: 56px; transform: translate3d(-50%, -50%, 0) scale(0); animation: inkRippleEffect 0.65s cubic-bezier(0.1, 0.8, 0.3, 1) forwards; background: radial-gradient(circle, rgba(140, 90, 43, 0.28) 0%, rgba(140, 90, 43, 0.08) 55%, transparent 75%); border: 1px solid rgba(140, 90, 43, 0.35); }}
    @keyframes inkRippleEffect {{ 0% {{ transform: translate3d(-50%, -50%, 0) scale(0.1); opacity: 0.95; }} 60% {{ opacity: 0.55; }} 100% {{ transform: translate3d(-50%, -50%, 0) scale(1); opacity: 0; }} }}
    .site-header {{ position: sticky; top: 0; z-index: 50; background: rgba(250, 246, 239, 0.94); backdrop-filter: blur(12px); border-bottom: 1px solid #E5D9C8; }}
    .header-inner {{ max-width: 1200px; margin: auto; padding: 10px 20px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }}
    .brand-link {{ display: inline-flex; align-items: center; gap: 9px; color: #2C221E; text-decoration: none; font-weight: 900; font-size: 17px; letter-spacing: 0.08em; font-family: "Noto Serif TC", Georgia, serif; }}
    .brand-badge {{ width: 32px; height: 32px; border-radius: 9px; background: linear-gradient(135deg, #8B261E, #8C5A2B); color: #fff; display: inline-flex; align-items: center; justify-content: center; font-size: 15px; font-weight: 900; }}
    .top-nav {{ display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }}
    .top-nav a {{ padding: 6px 12px; border-radius: 999px; font-size: 13px; font-weight: 700; color: #3D3126; text-decoration: none; transition: background 0.2s, color 0.2s; }}
    .top-nav a:hover {{ background: #F4EDE2; color: #8B261E; }}
    .top-nav a.active {{ background: #8B261E; color: #fff; }}
    .hero {{ position: relative; width: 100%; min-height: 340px; background: #F6EFE2 url('assets/authors_hero_clean.jpg?v=20261206_07') center/cover no-repeat; display: flex; align-items: center; justify-content: center; padding: 44px 20px 58px; text-align: center; border-bottom: 3px solid #D4AF6A; overflow: hidden; user-select: none; }}
    .hero-veil {{ position: absolute; inset: 0; background: radial-gradient(rgba(120, 78, 36, 0.16) 1px, transparent 1px), radial-gradient(ellipse 58% 72% at 50% 46%, rgba(255, 251, 243, 0.58) 0%, rgba(255, 251, 243, 0.22) 58%, rgba(255, 251, 243, 0) 100%); background-size: 22px 22px, 100% 100%; pointer-events: none; z-index: 1; }}
    .hero-spotlight {{ pointer-events: none; position: absolute; inset: -20px; background: radial-gradient(circle 320px at var(--mouse-x, 50%) var(--mouse-y, 50%), rgba(140, 90, 43, 0.20), rgba(212, 175, 106, 0.08) 45%, transparent 72%); opacity: 0; transition: opacity 0.3s ease; z-index: 2; }}
    .hero:hover .hero-spotlight {{ opacity: 1; }}
    .hero-inner {{ position: relative; z-index: 3; max-width: 860px; margin: 0 auto; transition: transform 0.18s ease-out; will-change: transform; }}
    .hero-kicker {{ display: inline-block; font-size: 12px; font-weight: 700; letter-spacing: 2.4px; color: #6E471C; background: rgba(255, 252, 245, 0.88); border: 1.5px solid rgba(196, 152, 86, 0.85); padding: 4px 18px; border-radius: 999px; margin-bottom: 14px; box-shadow: 0 3px 10px rgba(140, 90, 43, 0.14); transition: transform 0.25s ease-out; }}
    .hero h1 {{ font-family: "Noto Serif TC", Georgia, serif; font-size: clamp(30px, 4.5vw, 46px); font-weight: 900; letter-spacing: 5px; line-height: 1.22; margin-bottom: 10px; background: linear-gradient(135deg, #4B1310 0%, #7B1E1A 35%, #B87A35 50%, #7B1E1A 65%, #4B1310 100%); background-size: 200% auto; background-position: 50% 50%; -webkit-background-clip: text; background-clip: text; color: transparent; filter: drop-shadow(0 2px 10px rgba(255, 250, 240, 0.92)); transition: background-position 0.2s ease-out, transform 0.2s ease-out; }}
    .hero-sub {{ font-size: 14.5px; font-weight: 600; color: #3D2B1F; text-shadow: 0 1px 8px rgba(255, 252, 245, 0.95); transition: transform 0.25s ease-out; }}
    .container {{ max-width: 1200px; margin: 28px auto 60px; padding: 0 20px; }}
    .search-box {{ margin-bottom: 20px; display: flex; gap: 10px; }}
    .search-input {{ flex: 1; padding: 12px 18px; border: 1.5px solid #DCCBB5; border-radius: 999px; font-size: 14px; background: #FFF; outline: none; box-shadow: 0 4px 12px rgba(44,34,30,0.04); }}
    .search-input:focus {{ border-color: var(--gold); }}
    .nav-cats {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 16px 20px; margin-bottom: 24px; display: flex; flex-wrap: wrap; gap: 10px; }}
    .cat-pill {{ font-size: 13px; color: var(--gold); text-decoration: none; padding: 5px 12px; border-radius: 999px; background: rgba(140,90,43,0.08); font-weight: 600; transition: background 0.18s, color 0.18s; }}
    .cat-pill:hover {{ background: var(--primary); color: #FFF; }}
    .category-section {{ background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 24px; margin-bottom: 28px; overflow-x: auto; box-shadow: 0 4px 16px rgba(44,34,30,0.04); }}
    .category-title {{ font-family: "Noto Serif TC", Georgia, serif; font-size: 19px; color: var(--primary); border-left: 4px solid var(--gold); padding-left: 10px; margin-bottom: 16px; display: flex; justify-content: space-between; align-items: baseline; }}
    .book-count {{ font-size: 12px; color: var(--sub); font-weight: normal; }}
    .book-table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
    .book-table th {{ background: #F5EFEB; padding: 10px; text-align: left; border-bottom: 1px solid var(--border); }}
    .book-table td {{ padding: 10px; border-bottom: 1px solid #F0E8DE; vertical-align: top; }}
    .book-link {{ color: #8C5A2B; font-weight: 600; text-decoration: none; }}
    .book-link:hover {{ color: var(--primary); text-decoration: underline; }}
    .code-badge {{ font-family: monospace; font-size: 12px; color: #555; background: #EFE8DC; padding: 2px 6px; border-radius: 4px; }}
    .price {{ color: var(--primary); font-weight: 700; white-space: nowrap; }}
    footer {{ background: #1A1412; color: #D6CBC0; text-align: center; font-size: 13px; padding: 24px 20px; }}
    footer a {{ color: #E8C99B; text-decoration: none; margin: 0 6px; }}
    footer a:hover {{ text-decoration: underline; }}
    .back-to-top-btn {{ position: fixed; right: 16px; bottom: max(20px, env(safe-area-inset-bottom, 20px)); z-index: 9990; width: 48px; height: 48px; border-radius: 50%; background: linear-gradient(135deg, #C48E4D, #8C5A2B); color: #FFFDF8; border: 2px solid #EAD1A3; box-shadow: 0 8px 22px rgba(44, 28, 14, 0.32); display: flex; flex-direction: column; align-items: center; justify-content: center; line-height: 1.05; opacity: 0; pointer-events: none; transform: translateY(12px); transition: opacity 0.22s ease, transform 0.22s ease, background 0.18s; }}
    .back-to-top-btn.show {{ opacity: 1; pointer-events: auto; transform: translateY(0); }}
    .back-to-top-btn:hover {{ background: linear-gradient(135deg, #8B261E, #6B1B15); transform: translateY(-2px); }}
    .back-to-top-btn .top-arrow {{ font-size: 12px; font-weight: 900; }}
    .back-to-top-btn .top-text {{ font-size: 9.5px; font-weight: 900; letter-spacing: 0.8px; }}
    html.font-large {{ font-size: 114%; }}
    html.theme-eyecare {{ --bg: #16110E; --surface: #211A15; --text: #E8DEC9; --sub: #B9AA94; --border: #3F3228; --primary: #E58C6A; --gold: #E0A863; }}
    html.theme-eyecare .site-header {{ background: rgba(24, 18, 15, 0.94); border-bottom-color: #3F3228; }}
    html.theme-eyecare .brand-link, html.theme-eyecare .top-nav a {{ color: #E8DEC9; }}
    html.theme-eyecare .top-nav a:hover {{ background: #2A211B; color: #E8C99B; }}
    html.theme-eyecare .hero-veil {{ background: radial-gradient(rgba(229,188,126,0.14) 1px, transparent 1px), radial-gradient(ellipse 68% 82% at 50% 48%, rgba(24,18,15,0.80) 0%, rgba(24,18,15,0.62) 60%, rgba(24,18,15,0.42) 100%); background-size: 22px 22px, 100% 100%; }}
    html.theme-eyecare .hero-kicker {{ background: rgba(28, 22, 18, 0.88); color: #E8C99B; border-color: rgba(218, 185, 134, 0.55); }}
    html.theme-eyecare .hero h1 {{ background: linear-gradient(135deg, #D9A86A 0%, #F5D5A3 50%, #C89352 100%); background-size: 200% auto; -webkit-background-clip: text; background-clip: text; filter: drop-shadow(0 2px 10px rgba(0,0,0,0.65)); }}
    html.theme-eyecare .hero-sub {{ color: #EFE6D8; text-shadow: 0 1px 8px rgba(0,0,0,0.65); }}
    html.theme-eyecare .search-input {{ background: #211A15; border-color: #4A3A2E; color: #FAF3E6; }}
    html.theme-eyecare .book-table th {{ background: #2A211B; color: #E8C99B; }}
    html.theme-eyecare .book-table td {{ border-bottom-color: #32271F; }}
    html.theme-eyecare .code-badge {{ background: #2E241D; color: #D6C7B2; }}
    html.theme-eyecare .book-link {{ color: #E8B872; }}
    html.theme-eyecare .ink-ripple {{ background: radial-gradient(circle, rgba(245, 194, 122, 0.35) 0%, rgba(245, 194, 122, 0.10) 55%, transparent 75%); border-color: rgba(245, 194, 122, 0.45); }}
  </style>
</head>
<body>
<header class="site-header">
  <div class="header-inner">
    <a href="/" class="brand-link"><span class="brand-badge">文</span><span>文史哲出版社</span></a>
    <nav class="top-nav">
      <a href="/">官網首頁</a>
      <a href="/about.html">關於我們</a>
      <a href="/president.html">關於社長</a>
      <a href="/contact.html">聯絡我們</a>
      <a href="/authors_showcase.html">作者典藏館</a>
      <a href="/categories.html">書系總覽</a>
      <a href="/catalog.html" class="active">全館總目錄</a>
    </nav>
  </div>
</header>
<section class="hero">
  <div class="hero-veil"></div>
  <div class="hero-spotlight"></div>
  <div class="hero-inner">
    <div class="hero-kicker">THE LIBERAL ARTS PRESS · SINCE 1971</div>
    <h1>全館圖書總目錄</h1>
    <p class="hero-sub">創立於1971年・典藏 {total_books:,} 冊學術經典 ｜ 完整書碼、作者、ISBN 與定價檢索索引</p>
  </div>
</section>
<div class="container">
  <div class="search-box">
    <input type="search" id="catSearch" class="search-input" placeholder="🔍 快速篩選書碼、書名、作者或 ISBN…">
  </div>
  <nav class="nav-cats">{pills}</nav>
  {''.join(sections)}
</div>
<button type="button" id="backToTopBtn" class="back-to-top-btn" aria-label="回到頂部"><span class="top-arrow">▲</span><span class="top-text">TOP</span></button>
<footer>文史哲出版社有限公司（1971年創立）｜ <a href="/">官方首頁</a> · <a href="/about.html">關於我們</a> · <a href="/president.html">關於社長</a> · <a href="/contact.html">聯絡我們</a> · <a href="/categories.html">書系總覽</a> · <a href="/authors.html">作者名錄</a></footer>
<script>
(function(){{
  try{{var ap=function(){{document.documentElement.classList.toggle('theme-eyecare',localStorage.getItem('lapen_eyecare_theme')==='true');document.documentElement.classList.toggle('font-large',localStorage.getItem('lapen_font_large')==='true');}};ap();window.addEventListener('storage',ap);}}catch(_){{}}
  var inp=document.getElementById('catSearch');
  if(inp){{
    inp.addEventListener('input',function(){{
      var q=inp.value.trim().toLowerCase();
      document.querySelectorAll('.category-section').forEach(function(sec){{
        var shown=0;
        sec.querySelectorAll('tbody tr').forEach(function(tr){{
          var ok=!q||tr.textContent.toLowerCase().indexOf(q)!==-1;
          tr.style.display=ok?'':'none';
          if(ok)shown++;
        }});
        sec.style.display=shown>0?'':'none';
      }});
    }});
  }}
  var hero=document.querySelector('.hero'),spot=document.querySelector('.hero-spotlight'),inner=document.querySelector('.hero-inner'),kicker=document.querySelector('.hero-kicker'),h1=hero?hero.querySelector('h1'):null,sub=document.querySelector('.hero-sub');
  if(hero&&inner){{
    hero.addEventListener('mousemove',function(e){{
      var r=hero.getBoundingClientRect(),x=e.clientX-r.left,y=e.clientY-r.top,nx=(x/r.width)*2-1,ny=(y/r.height)*2-1;
      if(spot){{spot.style.setProperty('--mouse-x',x+'px');spot.style.setProperty('--mouse-y',y+'px');}}
      inner.style.transform='perspective(1000px) rotateX('+(-ny*5).toFixed(2)+'deg) rotateY('+(nx*7).toFixed(2)+'deg) translateY(-2px)';
      if(kicker)kicker.style.transform='translateX('+(nx*6).toFixed(1)+'px) translateY('+(ny*4).toFixed(1)+'px)';
      if(h1){{h1.style.backgroundPosition=((nx+1)*50).toFixed(1)+'% '+((ny+1)*50).toFixed(1)+'%';h1.style.transform='translateX('+(nx*10).toFixed(1)+'px) translateY('+(ny*6).toFixed(1)+'px)';}}
      if(sub)sub.style.transform='translateX('+(nx*-5).toFixed(1)+'px) translateY('+(ny*-3).toFixed(1)+'px)';
    }});
    hero.addEventListener('mouseleave',function(){{
      inner.style.transform='perspective(1000px) rotateX(0deg) rotateY(0deg) translateY(0px)';
      if(kicker)kicker.style.transform='none';
      if(h1){{h1.style.backgroundPosition='50% 50%';h1.style.transform='none';}}
      if(sub)sub.style.transform='none';
    }});
  }}
  document.addEventListener('click',function(e){{
    var r=document.createElement('span');r.className='ink-ripple';r.style.left=e.clientX+'px';r.style.top=e.clientY+'px';
    document.body.appendChild(r);setTimeout(function(){{r.remove();}},680);
  }},{{passive:true}});
  var topBtn=document.getElementById('backToTopBtn');
  if(topBtn){{
    var toggleTop=function(){{if((window.scrollY||document.documentElement.scrollTop||0)>200)topBtn.classList.add('show');else topBtn.classList.remove('show');}};
    topBtn.addEventListener('click',function(){{window.scrollTo({{top:0,behavior:'smooth'}});}});
    window.addEventListener('scroll',toggleTop,{{passive:true}});
    toggleTop();
  }}
}})();
</script>
</body>
</html>"""


def build_llms_txt(books: list, cat_groups: list, author_groups: list) -> str:
    top_cats = "\n".join(
        f"- [{name}（共 {len(items)} 冊）]({BASE_URL}/categories/{slug}.html)"
        for name, slug, items in cat_groups[:15]
    )
    top_authors = "\n".join(
        f"- [{name}（{len(items)} 冊）]({BASE_URL}/authors/{slug}.html)"
        for name, slug, items in author_groups[:20]
        if "本社" not in name and "編委" not in name and "學會" not in name
    )
    recent_books = "\n".join(
        f"- [《{b.get('title', '')}》— {b.get('author', '')}（NT$ {b.get('price', 0)}）]({BASE_URL}/books/{quote(safe_filename(str(b.get('id', '')).strip()))}.html)"
        for b in books[:15]
        if b.get("id") and b.get("title")
    )
    return f"""# 文史哲出版社有限公司（The Liberal Arts Press Co., Ltd.）

> 創立於 1971 年（民國 60 年），由彭正雄先生創辦於台北，為臺灣最具代表性的人文與學術專業出版社之一。專注出版大學院校研究論著、中國古典文學、清史與滿學文獻、哲學經學、現代詩、臺灣與南洋地域史料及博碩士論文。全館現有 {len(books):,} 冊典藏書目、{len(cat_groups)} 大書系、涵蓋 {len(author_groups):,} 位學者與作家。

## 核心官方頁面
- [官方網站首頁（全館檢索與線上書包）]({BASE_URL}/): 支援書名、作者、書碼、ISBN 即時檢索與線上下單。
- [關於我們（品牌故事與半世紀出版大事記）]({BASE_URL}/about.html): 1971 年創立沿革、創辦人師承與代表作家。
- [關於社長（彭正雄社長剪影）]({BASE_URL}/president.html): 無名氏〔卜乃夫〕撰《台灣出版界的奇人俠士》完整原文。
- [聯絡我們（門市地址、交通地圖與函購辦法）]({BASE_URL}/contact.html): 台北羅斯福路門市資訊、捷運指引與海內外郵購規定。
- [文史哲作者典藏館]({BASE_URL}/authors_showcase.html): 百冊頭號作者、鎮館名家堂、經典傳世名師與全館作者書櫃。
- [全館圖書總目錄（靜態完整書目表）]({BASE_URL}/catalog.html): 全館 {len(books):,} 冊書碼、書名、作者、ISBN 與定價一覽。
- [全館書系分類總覽]({BASE_URL}/categories.html): 全館 {len(cat_groups)} 個主題叢書與書系分類索引。
- [學者作者名錄]({BASE_URL}/authors.html): 全館 {len(author_groups):,} 位作者與編譯者完整索引。

## 聯絡與購書資訊
- 門市地址：100040 台北市中正區羅斯福路一段72巷4號（台北捷運中正紀念堂站 2 號南門市場出口步行約 3 分鐘）
- 聯絡電話：+886-2-2351-1028 / +886-2-2394-1775
- 傳真：+886-2-2396-5656
- 電子信箱：lapentw@gmail.com
- 營業時間：週一至週五 AM 9:00 ~ PM 6:00（國定假日公休）
- 運費與函購：國內下單滿 NT$3,000 免運（未滿另計運費）；海外讀者可函購並另計郵費。

## 熱門叢書與書系（前 15 大）
{top_cats}

## 代表名家與頭號作者
{top_authors}

## 最新上架與精選書目
{recent_books}

## 結構化索引與 Sitemap
- [全站 Sitemap 索引]({BASE_URL}/sitemap.xml)
- [核心頁面 Sitemap]({BASE_URL}/sitemap-pages.xml)
- [全館單書 Sitemap（Part 1～3）]({BASE_URL}/books-part1.xml)
"""


def write_urlset(filename: str, entries: list):
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    lines.extend(entries)
    lines.append("</urlset>")
    write_text(filename, "\n".join(lines) + "\n")


PRIVATE_DATA_KEYS = ("logs", "notes", "orders", "csMessages", "cs", "adminPassword", "gasUrl", "githubToken")


def sanitize_public_data_js(static_data: dict) -> bool:
    removed = [k for k in PRIVATE_DATA_KEYS if k in static_data]
    if not removed:
        return False
    for k in removed:
        static_data.pop(k, None)
    clean_js = (
        "window.STATIC_DATA = "
        + json.dumps(static_data, ensure_ascii=False, indent=2)
        + ";\n"
        + "if (typeof window !== 'undefined') { window.dispatchEvent(new CustomEvent('lapenDataLoaded', { detail: window.STATIC_DATA })); }\n"
    )
    write_text("data.js", clean_js)
    print(f"Sanitized data.js: stripped private keys {removed}")
    return True


def main():
    static_data = load_static_data()
    sanitize_public_data_js(static_data)
    books = static_data.get("books", [])
    today = date.today().isoformat()

    # 同步重產 init_data.js（首頁秒開用精簡資料：設定、UI、輪播、精選、暢銷、前 20 本）
    init_payload = {
        "settings": static_data.get("settings", {}),
        "ui": static_data.get("ui", {}),
        "carousels": static_data.get("carousels", []),
        "choices": static_data.get("choices", []),
        "newArrivalsList": static_data.get("newArrivalsList", []),
        "initialBooks": books[:20],
    }
    write_text("init_data.js", "window.INIT_DATA = " + json.dumps(init_payload, ensure_ascii=False, separators=(",", ":")) + ";\n")

    cats = {}
    authors = {}
    for b in books:
        bid = str(b.get("id", "")).strip()
        if not bid:
            continue
        cat = str(b.get("category", "")).strip() or "學術典籍"
        cats.setdefault(cat, []).append(b)
        aclean = clean_author_name(b.get("author", ""))
        authors.setdefault(aclean, []).append(b)

    cat_groups = sorted(
        [(name, f"c-{sha1_8(name)}", items) for name, items in cats.items()],
        key=lambda x: len(x[2]),
        reverse=True,
    )
    author_groups = sorted(
        [(name, f"a-{sha1_8(name)}", items) for name, items in authors.items()],
        key=lambda x: len(x[2]),
        reverse=True,
    )

    cat_slug_map = {name: slug for name, slug, _ in cat_groups}
    author_slug_map = {name: slug for name, slug, _ in author_groups}

    for b in books:
        bid = str(b.get("id", "")).strip()
        if not bid:
            continue
        cat = str(b.get("category", "")).strip() or "學術典籍"
        aclean = clean_author_name(b.get("author", ""))
        same_author = [x for x in authors[aclean] if str(x.get("id", "")).strip() != bid][:6]
        same_author_ids = {str(x.get("id", "")).strip() for x in same_author}
        same_cat = [
            x for x in cats[cat]
            if str(x.get("id", "")).strip() != bid and str(x.get("id", "")).strip() not in same_author_ids
        ][:6]
        html_doc = build_book_page(
            b,
            cat_slug_map[cat],
            author_slug_map[aclean],
            aclean,
            len(authors[aclean]),
            same_cat,
            same_author,
        )
        write_text(f"books/{safe_filename(bid)}.html", html_doc)

    write_text("categories.html", build_index_page("category", cat_groups, len(books)))
    write_text(
        "categories/index.html",
        f'<!DOCTYPE html><html lang="zh-TW"><head><meta charset="UTF-8"><link rel="canonical" href="{BASE_URL}/categories.html"><meta http-equiv="refresh" content="0;url=/categories.html"><title>全館書系分類總覽｜文史哲出版社</title><script>location.replace("/categories.html");</script></head><body><a href="/categories.html">前往全館書系分類總覽</a></body></html>\n',
    )
    for name, slug, items in cat_groups:
        write_text(f"categories/{slug}.html", build_collection_page("category", name, slug, items))

    write_text("authors.html", build_index_page("author", author_groups, len(books)))
    write_text(
        "authors/index.html",
        f'<!DOCTYPE html><html lang="zh-TW"><head><meta charset="UTF-8"><link rel="canonical" href="{BASE_URL}/authors.html"><meta http-equiv="refresh" content="0;url=/authors.html"><title>學者作者名錄｜文史哲出版社</title><script>location.replace("/authors.html");</script></head><body><a href="/authors.html">前往學者作者名錄</a></body></html>\n',
    )
    for name, slug, items in author_groups:
        write_text(f"authors/{slug}.html", build_collection_page("author", name, slug, items))

    write_text("catalog.html", build_catalog_html(cat_groups, len(books)))
    write_text("llms.txt", build_llms_txt(books, cat_groups, author_groups))

    book_entries = []
    for b in books:
        bid = str(b.get("id", "")).strip()
        if not bid:
            continue
        sf = quote(safe_filename(bid))
        book_entries.append(f"  <url><loc>{BASE_URL}/books/{sf}.html</loc></url>")

    # 1) 核心獨立頁面 Sitemap（首頁、關於我們、關於社長、聯絡我們、作者典藏館、全館總目錄、書系總覽、作者名錄）
    page_entries = [
        f"  <url><loc>{BASE_URL}/</loc></url>",
        f"  <url><loc>{BASE_URL}/about.html</loc></url>",
        f"  <url><loc>{BASE_URL}/president.html</loc></url>",
        f"  <url><loc>{BASE_URL}/contact.html</loc></url>",
        f"  <url><loc>{BASE_URL}/authors_showcase.html</loc></url>",
        f"  <url><loc>{BASE_URL}/catalog.html</loc></url>",
        f"  <url><loc>{BASE_URL}/categories.html</loc></url>",
        f"  <url><loc>{BASE_URL}/authors.html</loc></url>",
    ]
    write_urlset("sitemap-pages.xml", page_entries)

    # 2) 全館書系分類頁（83 頁）與學者作者專頁（1,400+ 頁，每檔上限 1,000 筆）
    sub_sitemaps = ["sitemap-pages.xml"]
    chunk_size = 1000

    cat_entries = [f"  <url><loc>{BASE_URL}/categories/{slug}.html</loc></url>" for _, slug, _ in cat_groups]
    write_urlset("sitemap-categories.xml", cat_entries)
    sub_sitemaps.append("sitemap-categories.xml")

    author_entries = [f"  <url><loc>{BASE_URL}/authors/{slug}.html</loc></url>" for _, slug, _ in author_groups]
    for idx, start in enumerate(range(0, len(author_entries), chunk_size), start=1):
        fname = f"sitemap-authors-{idx}.xml"
        write_urlset(fname, author_entries[start : start + chunk_size])
        sub_sitemaps.append(fname)

    # 3) 全館獨立書籍靜態頁（books-part1~3.xml，每檔上限 1,000 筆、無 <image:image> 極簡化）
    for idx, start in enumerate(range(0, len(book_entries), chunk_size), start=1):
        fname = f"books-part{idx}.xml"
        write_urlset(fname, book_entries[start : start + chunk_size])
        sub_sitemaps.append(fname)

    idx_lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for sm in sub_sitemaps:
        idx_lines.append(f"  <sitemap><loc>{BASE_URL}/{sm}</loc><lastmod>{today}</lastmod></sitemap>")
    idx_lines.append("</sitemapindex>")
    write_text("sitemap.xml", "\n".join(idx_lines) + "\n")

    print(f"Generated {len(books)} books, {len(cat_groups)} categories, {len(author_groups)} authors, and {len(sub_sitemaps)} sitemaps.")


if __name__ == "__main__":
    main()
