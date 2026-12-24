# 📖 文史哲出版社官方網站（The Liberal Arts Press）

本專案為 **文史哲出版社有限公司（創立於 1971 年）** 之官方網站靜態前台，專注文學、歷史、哲學、藝術史、語言文字學、宗教與人文社會科學學術出版。

🌐 **官方網站**：https://theliberalartspress.github.io/

---

## 🌟 網站架構與特色

1. **📚 全館 2,640+ 冊學術書目與靜態 SEO 架構**
   - 公開書目資料存放於 `data.js`（僅包含公開書籍、輪播圖與前台介面設定；自動化腳本會強制過濾任何非公開內部紀錄）。
   - 透過 `scripts/generate_static_books.py` 與 GitHub Actions 自動生成：
     - 全館單書靜態頁（`/books/{書碼}.html`，含 Schema.org `Book` / `BreadcrumbList` 與 Google Scholar `citation_*` 標籤）
     - 全館書系分類頁（`/categories.html`、`/categories/c-*.html`）
     - 學者作者名錄與專頁（`/authors.html`、`/authors/a-*.html`、`/authors_showcase.html`）
     - 全館總目錄（`/catalog.html`）、`llms.txt`、精簡拆分 Sitemap 與 IndexNow 即時推播。

2. **🛡️ 企業級安全防護**
   - 前台訂單送出、訂單查詢與客服留言全面經由 **Cloudflare Worker 安全閘道** 轉發，真實後端位址與驗證密鑰皆儲存於 Cloudflare 加密環境變數（Secrets）。
   - 結合來源網域白名單、Cloudflare Turnstile 無感人機驗證、Honeypot 蜜罐、單 IP 頻率限流、精確訂單查詢與個資遮罩。
   - 本公開倉庫**不包含**任何後台管理介面、後端原始碼、密碼或顧客個資。

3. **📖 友善閱讀與 PWA 支援**
   - 支援護眼暖色模式、大字體閱讀、離線快取（Service Worker）、簡繁搜尋容錯與多節點全球加速鏡像。

---

## 📁 主要目錄結構

```text
├── index.html                   # 官方網站主頁
├── app.min.js / styles.css      # 前台核心程式與靜態編譯樣式
├── data.js / init_data.js       # 公開書目與首頁秒開精簡資料
├── about.html / president.html / contact.html
├── authors_showcase.html        # 文史哲作者典藏館
├── catalog.html                 # 全館圖書總目錄
├── categories.html / categories/# 全館書系分類頁
├── authors.html / authors/      # 學者作者名錄與專頁
├── books/                       # 全館單書獨立靜態頁
├── assets/                      # 封面圖檔與視覺素材
├── scripts/generate_static_books.py  # 自動化脫敏、靜態頁與 Sitemap 建置腳本
├── sitemap.xml / robots.txt / llms.txt
└── README.md
```

---

## 📞 聯絡文史哲出版社

- **門市地址**：100040 台北市中正區羅斯福路一段 72 巷 4 號（捷運中正紀念堂站 2 號出口步行約 3 分鐘）
- **聯絡電話**：+886-2-2351-1028 / +886-2-2394-1775
- **電子信箱**：lapentw@gmail.com
