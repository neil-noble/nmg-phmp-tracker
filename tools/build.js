// Builds two public pages, both saving to / reading from Firebase apps/phmp with the same team login:
//   docs/index.html          PHMP dashboard + tracker (src/app.html + private/actions.json)
//   docs/planner/index.html  Safety Planner (src/planner.html + private/inspections.json), read-only
// Each is gzip + AES-256-GCM encrypted behind the team password (same scheme as NMG Document Control).
// Also writes private/preview.html and private/planner_preview.html (plain, browser-only storage) for local checks.
// Usage: node tools/build.js
const fs = require('fs'), path = require('path'), zlib = require('zlib'), crypto = require('crypto');
const ROOT = path.join(__dirname, '..');
const PW = fs.readFileSync(path.join(ROOT, 'private', 'team-code.txt'), 'utf8').trim();
const FB = JSON.parse(fs.readFileSync(path.join(ROOT, 'private', 'firebase-config.json'), 'utf8'));
const DATA = JSON.parse(fs.readFileSync(path.join(ROOT, 'private', 'actions.json'), 'utf8'));
const PLAN = JSON.parse(fs.readFileSync(path.join(ROOT, 'private', 'inspections.json'), 'utf8'));
const EMAIL = 'phmp@nmg-hygiene-planner.web.app';
const FBV = '10.14.1';
const logo = 'data:image/png;base64,' + fs.readFileSync(path.join(ROOT, 'src', 'nmg-logo-reversed.png')).toString('base64');
const fill = (file, data) => {
  const html = fs.readFileSync(path.join(ROOT, 'src', file), 'utf8');
  if (!html.includes('/*DATA*/null') || !html.includes('/*LOGO*/')) throw new Error('placeholders missing in ' + file);
  return html.replace('/*DATA*/null', () => JSON.stringify(data).replace(/</g, '\\u003c')).replace('/*LOGO*/', () => logo);
};

const fbBackend = `<script>
(function(){
 var PW=window.__PHK||"";try{delete window.__PHK}catch(e){window.__PHK=undefined}
 var ready=Promise.resolve(false),root=null,aCb=null,lCb=null;
 try{
  if(!window.firebase)throw new Error("Firebase SDK not loaded");
  firebase.initializeApp(${JSON.stringify(FB)});
  var db=firebase.firestore();root=db.doc("apps/phmp");
  var auth=firebase.auth();
  ready=auth.setPersistence(firebase.auth.Auth.Persistence.NONE)
   .then(function(){return auth.signInWithEmailAndPassword(${JSON.stringify(EMAIL)},PW)})
   .then(function(){
     root.collection("actions").onSnapshot(function(q){var o={};q.forEach(function(d){o[d.id]=d.data()});aCb&&aCb(o)},function(e){console.warn("actions",e&&e.code)});
     root.collection("log").orderBy("at","desc").limit(200).onSnapshot(function(q){var a=[];q.forEach(function(d){a.push(d.data())});lCb&&lCb(a)},function(e){console.warn("log",e&&e.code)});
     return true},function(e){console.warn("sign-in failed",e&&e.code);return false});
 }catch(e){console.warn("firebase unavailable",e)}
 window.MSMS_BACKEND={ready:ready,
  onActions:function(cb){aCb=cb},onLog:function(cb){lCb=cb},
  save:function(id,rec,entry){return ready.then(function(ok){if(!ok)throw new Error("not signed in");
    var b=root.firestore.batch();b.set(root.collection("actions").doc(id),rec);b.set(root.collection("log").doc(),entry);return b.commit()})}};
})();
</script>`;

const localBackend = `<script>
(function(){var K="phmp-preview",aCb=null,lCb=null;
 function load(){try{return JSON.parse(localStorage.getItem(K))||{a:{},l:[]}}catch(e){return{a:{},l:[]}}}
 window.MSMS_BACKEND={ready:Promise.resolve(true),
  onActions:function(cb){aCb=cb;setTimeout(function(){cb(load().a)})},onLog:function(cb){lCb=cb;setTimeout(function(){cb(load().l)})},
  save:function(id,rec,entry){var s=load();s.a[id]=rec;s.l.unshift(entry);s.l=s.l.slice(0,200);localStorage.setItem(K,JSON.stringify(s));aCb&&aCb(s.a);lCb&&lCb(s.l);return Promise.resolve()}};
})();
</script>`;

const plannerBackend = `<script>
(function(){
 var PW=window.__PHK||"";try{delete window.__PHK}catch(e){window.__PHK=undefined}
 var ready=Promise.resolve(false),pCb=null;
 try{
  if(!window.firebase)throw new Error("Firebase SDK not loaded");
  firebase.initializeApp(${JSON.stringify(FB)});
  var db=firebase.firestore(),auth=firebase.auth();
  ready=auth.setPersistence(firebase.auth.Auth.Persistence.NONE)
   .then(function(){return auth.signInWithEmailAndPassword(${JSON.stringify(EMAIL)},PW)})
   .then(function(){
     db.collection("apps/phmp/planner").onSnapshot(function(q){var o={};q.forEach(function(d){o[d.id]=d.data()});pCb&&pCb(o)},function(e){console.warn("planner",e&&e.code)});
     return true},function(e){console.warn("sign-in failed",e&&e.code);return false});
 }catch(e){console.warn("firebase unavailable",e)}
 window.PLANNER_BACKEND={ready:ready,onPlanner:function(cb){pCb=cb}};
})();
</script>`;

const localPlanner = `<script>
window.PLANNER_BACKEND={ready:Promise.resolve(true),onPlanner:function(cb){setTimeout(function(){cb(JSON.parse(localStorage.getItem("phmp-planner")||"{}"))})}};
</script>`;

const inject = (html, be) => html.replace('</head>', () => be + '\n</head>');
const ITER = 310000;
const sdk = ['app', 'auth', 'firestore'].map(m => `<script src="https://www.gstatic.com/firebasejs/${FBV}/firebase-${m}-compat.js"></script>`).join('\n');
function publish(out, inner, title, intro) {
  const salt = crypto.randomBytes(16), iv = crypto.randomBytes(12);
  const c = crypto.createCipheriv('aes-256-gcm', crypto.pbkdf2Sync(PW, salt, ITER, 32, 'sha256'), iv);
  const ct = Buffer.concat([c.update(zlib.gzipSync(Buffer.from(inner, 'utf8'), { level: 9 })), c.final(), c.getAuthTag()]);
  const payload = { v: 1, it: ITER, s: salt.toString('base64'), i: iv.toString('base64'), d: ct.toString('base64') };
  const page = fs.readFileSync(path.join(__dirname, 'loader.html'), 'utf8')
    .replaceAll('<!--TITLE-->', title).replace('<!--INTRO-->', intro)
    .replace('<!--FIREBASE-->', sdk).replace('/*PAYLOAD*/null', JSON.stringify(payload));
  if (/Find and file|Cloudkicker|bowtie|OZL-|Ozland|NMG-CPO-FRM/i.test(page)) throw new Error('plaintext leaked into ' + out);
  const file = path.join(ROOT, 'docs', out);
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, page);
  console.log(out, 'plain', inner.length, 'bytes; encrypted page', page.length, 'bytes');
}

const app = fill('app.html', DATA), planner = fill('planner.html', PLAN);
fs.writeFileSync(path.join(ROOT, 'private', 'preview.html'), inject(app, localBackend));
fs.writeFileSync(path.join(ROOT, 'private', 'plain.html'), inject(app, fbBackend));
fs.writeFileSync(path.join(ROOT, 'private', 'planner_preview.html'), inject(planner, localPlanner));
publish('index.html', inject(app, fbBackend), 'NMG PHMP Compliance Tracker',
  'Crown Prince principal hazard (PHMP) action plan and progress dashboard. Enter the team password to open it.');
publish('planner/index.html', inject(planner, plannerBackend), 'NMG Safety Planner',
  'Crown Prince safety inspections: what is due, done and missed. Enter the team password to open it.');
console.log(DATA.actions.length, 'actions,', PLAN.groups.flatMap(g => g.items).length, 'inspections');
