// Overlay the public HTML site onto an existing compiled application artifact.
// Preserve all app modules and their hashed URLs; only move its HTML to /app/.
const fs = require('node:fs');
const path = require('node:path');
const dist = path.resolve(process.argv[2] || 'dist');
const source = __dirname;
let app = fs.readFileSync(path.join(dist, 'index.html'), 'utf8');
const pattern = /<script\b(?=[^>]*\btype="module")(?=[^>]*\bsrc="([^"]+)")[^>]*><\/script>/;
const match = app.match(pattern);
if (!match || !match[1].startsWith('/assets/')) throw Error('Expected a compiled app entry before preparing the public site');
app = app.replace(pattern, '<script type="module" src="/site-assets/app-entry-v1.js"></script>');
app = app.replace(/<link\s+rel="icon"[^>]*>/g, '<link rel="icon" type="image/svg+xml" href="/site-assets/brand-mark-v2.svg">');
app = app.replace('</head>', '<meta name="robots" content="noindex, nofollow"></head>');
fs.mkdirSync(path.join(dist, 'app'), { recursive: true });
fs.writeFileSync(path.join(dist, 'app/index.html'), app);
fs.cpSync(path.join(source, 'assets'), path.join(dist, 'site-assets'), { recursive: true, filter: name => !name.endsWith('.png') });
const bootstrap = fs.readFileSync(path.join(source, 'assets/app-entry-v1.js'), 'utf8').replace('__APP_ENTRY__', match[1]);
fs.writeFileSync(path.join(dist, 'site-assets/app-entry-v1.js'), bootstrap);
for (const directory of ['dang-nhap', 'dang-ky', 'chinh-sach-bao-mat', 'dieu-khoan-su-dung']) fs.cpSync(path.join(source, directory), path.join(dist, directory), { recursive: true });
for (const name of ['index.html', 'robots.txt', 'sitemap.xml']) fs.copyFileSync(path.join(source, name), path.join(dist, name));
console.log(JSON.stringify({ publicHome: '/', application: '/app/', entry: match[1] }));
