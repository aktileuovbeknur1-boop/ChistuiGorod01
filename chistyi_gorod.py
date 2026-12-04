#!/usr/bin/env python3
"""
«Чистый город» на Python. Нужен только Python 3.8+, библиотеки устанавливать не надо.

Запуск:   python chistyi_gorod.py
Открыть:  http://localhost:8000

Данные хранятся в файле chistyi_gorod.db рядом с программой.
Если рядом лежит cleanup.jpg, он станет баннером.
"""
import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

BASE = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("DB_PATH", BASE / "chistyi_gorod.db"))
HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8000"))
SECURE = os.environ.get("SECURE_COOKIE") == "1"   # включить на https
MAX_BODY = 4 * 1024 * 1024
SESSION_DAYS = 7
ITERATIONS = 200_000
OWNER_NAME = "Владелец"
# Соль и хэш пароля владельца из прежней HTML-версии: пароль остаётся тем же.
OWNER_SALT = "8e43f214191bdcf6"
OWNER_HASH = "42d048bcaaccbb1402c8bf119b474209a96355abdfc1679db4b8edb03cf99ba1"
FAILS = {}  # неудачные входы по IP

# ---------------------------------------------------------------- переводы
# Каждая строка: ключ | русский | English | Qaraqalpaqsha
TEXTS = """
title|Чистый город|Clean City|Taza qala
guest|Гость|Guest|Meyman
owner|Владелец|Owner|Iyesi
admin|Администратор|Administrator|Administrator
user|Пользователь|User|Paydalanıwshı
role|Роль|Role|Rol
login|Войти|Log in|Kiriw
logout|Выйти|Log out|Shıǵıw
register|Регистрация|Sign up|Dizimnen ótiw
profile|Профиль|Profile|Profil
panel|Панель администратора|Admin panel|Admin paneli
home|На главную|Home|Bas betke
welcome|Добро пожаловать! Войдите или создайте аккаунт.|Welcome! Log in or create an account.|Xosh keldińiz! Kiriń yamasa akkaunt jaratıń.
name|Имя пользователя|Username|Paydalanıwshı atı
password|Пароль (минимум 4 символа)|Password (at least 4 characters)|Parol (kem degende 4 belgi)
repeat|Повтори пароль|Repeat password|Paroldi qaytalań
cur_pass|Текущий пароль|Current password|Házirgi parol
banner|Вместе сделаем город чище!|Together we make the city cleaner!|Birgelikte qalanı tazaraq etemiz!
type_ph|Выбери тип мусора|Choose trash type|Shıǵındı túrin tańlań
ty0|Мусор на улице|Litter on the street|Kóshedegi shıǵındı
ty1|Переполненный контейнер|Overflowing bin|Tolıp ketken konteyner
ty2|Грязное место в парке|Dirty place in the park|Parktegi kirli jay
ty3|Мусор в остановке|Trash at a bus stop|Toqtawdaǵı shıǵındı
ty4|Мусор в школе|Trash at school|Mektepdegi shıǵındı
ty5|Мусор в детском саду|Trash at kindergarten|Balalar baqshasındaǵı shıǵındı
ty6|Другое|Other|Basqa
desc|Описание|Description|Táriyp
no_desc|Без описания|No description|Táriyp joq
my_loc|Где я|Find me|Men qayerdemen
pick_hint|Нажми на карту, чтобы выбрать место.|Tap the map to choose a place.|Jerdi tańlaw ushın kartanı basıń.
photo|Фото|Photo|Foto
no_photo|нет фото|no photo|foto joq
send|Отправить|Send|Jiberiw
trashmap|Карта мусора|Trash map|Shıǵındı kartası
total|Всего|Total|Jámi
sent|Отправлено|Sent|Jiberildi
done|Убрано|Cleaned|Tazalandı
all|Все|All|Barlıǵı
empty|Пока здесь пусто|Nothing here yet|Házirshe bos
help|Помогу убрать|I’ll help clean|Járdem beremen
helpers|Помогают убрать|Helping to clean|Járdemlesiwshiler
mark|Отметить убранным|Mark as cleaned|Tazalandı dep belgilew
delete|Удалить|Delete|Óshiriw
confirm|Точно удалить?|Delete for sure?|Anıq óshiresizbe?
my_reports|Мои фото|My reports|Meniń xabarlarım
helped|Помог другим|Helped others|Basqalarǵa járdem
recent|Мои последние публикации|My latest reports|Sońǵı xabarlarım
avatar|Изменить аватар|Change avatar|Avatardı ózgertiw
rename|Изменить имя|Change name|Attı ózgertiw
chpass|Сменить пароль|Change password|Paroldi ózgertiw
save|Сохранить|Save|Saqlaw
users|Пользователи|Users|Paydalanıwshılar
posts|Последние публикации|Latest reports|Sońǵı xabarlar
add_admin|Добавить администратора|Add administrator|Administrator qosıw
m_saved|Готово.|Done.|Tayın.
m_sent|Сообщение сохранено. Спасибо!|Report saved. Thank you!|Xabar saqlandı. Raxmet!
m_cleaned|Мусор убран. Спасибо!|Trash cleaned up. Thank you!|Shıǵındı tazalandı. Raxmet!
m_helping|Спасибо! Ты в списке помощников.|Thanks! You’re on the helpers list.|Raxmet! Siz dizimge qosıldıńız.
m_bad_login|Неверное имя или пароль.|Wrong name or password.|At yamasa parol qáte.
m_wait|Слишком много попыток. Подожди минуту.|Too many attempts. Wait a minute.|Urınıwlar kóp. Bir minut kútiń.
m_name|Введи имя до 20 символов.|Enter a name up to 20 characters.|20 belgige shekem at kiritiń.
m_taken|Это имя занято.|This name is taken.|Bul at bánt.
m_short|Пароль — минимум 4 символа.|Password must be at least 4 characters.|Parol kem degende 4 belgi.
m_mismatch|Пароли не совпадают.|Passwords don’t match.|Parollar sáykes kelmeydi.
m_cur|Текущий пароль неверный.|Current password is wrong.|Házirgi parol qáte.
m_type|Выбери тип мусора.|Choose the trash type.|Shıǵındı túrin tańlań.
m_geo|Укажи место на карте.|Mark the place on the map.|Jerdi kartadan kórsetiń.
m_photo|Не удалось принять это фото.|Couldn’t accept this photo.|Bul fotonı qabıllaw múmkin bolmadı.
m_geo_fail|Не удалось определить место. Разреши геолокацию.|Couldn’t get location. Allow access.|Jaylasıw anıqlanbadı. Ruqsat beriń.
m_denied|Нет доступа.|No access.|Ruqsat joq.
"""
LANGS = ("ru", "en", "kk")
I18N = {lang: {} for lang in LANGS}
for _line in TEXTS.strip().splitlines():
    _key, *_values = _line.split("|")
    for _lang, _value in zip(LANGS, _values):
        I18N[_lang][_key] = _value

# ---------------------------------------------------------------- оформление
CSS = """
:root{--green:#2E8B57;--dark:#1F6B43;--bg:#EAF6EE;--text:#183D2C;--muted:#536E5E;
--orange:#E65100;--red:#B3402A;--line:#A8DDBB;--card:#fff;--accent:#1F6B43}
[data-theme=dark]{color-scheme:dark;--bg:#101A14;--text:#E3F1E8;--muted:#9FB8A8;--line:#2C4A39;
--card:#1A2A21;--accent:#6FD49A;--green:#2F7D52;--dark:#25663F;--orange:#FF8A3D;--red:#E0664F}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:16px/1.4 system-ui,Roboto,Arial,sans-serif}
header{background:var(--green);color:#fff;text-align:center;font-weight:700;text-transform:uppercase;padding:14px;font-size:18px}
main{max-width:520px;margin:0 auto;padding:10px}
input,select,button,.btn{font:inherit;width:100%;padding:11px 12px;border-radius:8px;border:1px solid var(--line);background:var(--card);color:var(--text)}
button,.btn{display:block;background:var(--green);color:#fff;border:0;font-weight:700;font-size:14px;text-align:center;text-decoration:none;cursor:pointer}
.gray{background:#546E7A}.red{background:var(--red)}.orange{background:var(--orange)}
form{display:grid;gap:8px;margin:0}
.bar{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px}
.bar>*{flex:1}.bar button,.bar .btn{padding:8px 10px;white-space:nowrap}
.panel{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:12px;margin-bottom:10px;display:grid;gap:8px}
.note{font-size:13px;color:var(--muted)}
.toast{background:var(--dark);color:#fff;padding:12px;border-radius:10px;margin-bottom:10px}
.banner{border-radius:12px;overflow:hidden;background:#e6f4ea;margin-bottom:10px;text-align:center}
.banner img{width:100%;max-height:230px;object-fit:cover;display:block}
.banner div{padding:10px;font-weight:700;color:#1F6B43}.big{font-size:54px}
.card{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:8px;display:grid;grid-template-columns:84px 1fr;gap:8px;margin-bottom:8px}
.thumb{width:84px;height:84px;object-fit:cover;border-radius:8px;background:var(--bg);display:grid;place-items:center;font-size:12px;text-align:center}
.info{font-size:13px;overflow-wrap:anywhere}
.acts{grid-column:1/-1;display:flex;gap:6px}.acts form{flex:1}.acts button{padding:8px 4px;font-size:13px}
.st-sent{color:var(--orange);font-weight:700}.st-done{color:var(--accent);font-weight:700}
.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}
.metrics div{background:var(--bg);border-radius:8px;padding:8px 4px;text-align:center;font-size:12px}
.metrics b{display:block;font-size:20px;color:var(--accent)}
.avatar{width:76px;height:76px;border-radius:50%;object-fit:cover;margin:0 auto;display:grid;place-items:center;background:var(--bg);font-size:42px}
.map{height:300px;border-radius:8px;z-index:0}.map.tall{height:65vh}
.row{display:flex;justify-content:space-between;align-items:center;gap:8px}.row button{width:auto;padding:7px 12px}
#preview{max-height:140px;max-width:100%;border-radius:8px}
"""

# Браузеру всё же нужно немного JavaScript: карта, GPS и сжатие фото перед отправкой.
JS = """
document.querySelectorAll('form[data-confirm]').forEach(function(f){
  f.addEventListener('submit',function(e){if(!confirm(f.dataset.confirm))e.preventDefault();});
});
document.querySelectorAll('input[type=file][data-target]').forEach(function(inp){
  inp.addEventListener('change',function(){
    var f=inp.files[0], hidden=document.getElementById(inp.dataset.target);
    var btn=inp.form.querySelector('[type=submit]');
    hidden.value=''; if(!f)return;
    btn.disabled=true;
    var url=URL.createObjectURL(f), img=new Image();
    img.onload=function(){
      var k=Math.min(1,1000/Math.max(img.width,img.height)), c=document.createElement('canvas');
      c.width=Math.round(img.width*k); c.height=Math.round(img.height*k);
      var x=c.getContext('2d'); x.fillStyle='#fff'; x.fillRect(0,0,c.width,c.height);
      x.drawImage(img,0,0,c.width,c.height);
      hidden.value=c.toDataURL('image/jpeg',0.72);
      var p=inp.form.querySelector('#preview'); if(p){p.src=hidden.value;p.hidden=false;}
      URL.revokeObjectURL(url); btn.disabled=false;
    };
    img.onerror=function(){URL.revokeObjectURL(url);inp.value='';btn.disabled=false;alert(inp.dataset.error);};
    img.src=url;
  });
});
function makeMap(id){
  var map=L.map(id).setView([41.3,64.5],5);
  L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
    {maxZoom:19,attribution:'Tiles &copy; Esri'}).addTo(map);
  return map;
}
var pick=document.getElementById('pick');
if(pick){
  var map=window.L?makeMap('pick'):null, marker=null;
  var setPoint=function(lat,lon){
    document.getElementById('lat').value=lat.toFixed(5);
    document.getElementById('lon').value=lon.toFixed(5);
    document.getElementById('coords').textContent=lat.toFixed(5)+', '+lon.toFixed(5);
    if(!map)return;
    if(marker)marker.setLatLng([lat,lon]); else{
      marker=L.marker([lat,lon],{draggable:true}).addTo(map);
      marker.on('dragend',function(){var p=marker.getLatLng().wrap();setPoint(p.lat,p.lng);});
    }
  };
  if(map)map.on('click',function(e){var p=e.latlng.wrap();setPoint(p.lat,p.lng);});
  document.getElementById('locate').addEventListener('click',function(){
    var fail=function(){alert(pick.dataset.error);};
    if(!navigator.geolocation)return fail();
    navigator.geolocation.getCurrentPosition(function(p){
      setPoint(p.coords.latitude,p.coords.longitude);
      if(map)map.setView([p.coords.latitude,p.coords.longitude],17);
    },fail,{enableHighAccuracy:true,timeout:20000});
  });
}
var all=document.getElementById('trashmap');
if(all&&window.L){
  var m=makeMap('trashmap'), pts=[];
  JSON.parse(document.getElementById('points').textContent).forEach(function(r){
    var d=document.createElement('div');
    if(r.photo){var i=document.createElement('img');i.src=r.photo;i.style.width='180px';d.appendChild(i);}
    r.lines.forEach(function(s){var e=document.createElement('div');e.textContent=s;d.appendChild(e);});
    L.circleMarker([r.lat,r.lon],{radius:10,color:r.done?'#2E8B57':'#E65100',fillOpacity:.7}).bindPopup(d).addTo(m);
    pts.push([r.lat,r.lon]);
  });
  if(pts.length)m.fitBounds(pts,{padding:[40,40],maxZoom:17});
}
"""


# ---------------------------------------------------------------- база и пароли
def db():
    con = sqlite3.connect(DB_PATH, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), ITERATIONS)
    return salt, "pbkdf2$" + digest.hex()


def check_password(password, salt, stored):
    if stored.startswith("pbkdf2$"):
        actual = hash_password(password, salt)[1]
    else:  # старый формат владельца: SHA-256("соль:пароль")
        actual = hashlib.sha256(f"{salt}:{password}".encode()).hexdigest()
    return hmac.compare_digest(actual, stored)


def init_db():
    with closing(db()) as con, con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY, name TEXT NOT NULL, name_key TEXT NOT NULL UNIQUE,
          salt TEXT NOT NULL, hash TEXT NOT NULL, role TEXT NOT NULL, avatar BLOB);
        CREATE TABLE IF NOT EXISTS sessions(
          token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          expires REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS reports(
          id INTEGER PRIMARY KEY AUTOINCREMENT, created TEXT NOT NULL, lat REAL NOT NULL, lon REAL NOT NULL,
          type INTEGER NOT NULL, description TEXT NOT NULL, photo BLOB,
          user_id INTEGER REFERENCES users(id) ON DELETE SET NULL, done INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS helpers(
          report_id INTEGER NOT NULL REFERENCES reports(id) ON DELETE CASCADE,
          user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
          PRIMARY KEY(report_id, user_id));
        """)
        if not con.execute("SELECT 1 FROM users WHERE role='owner'").fetchone():
            con.execute("INSERT INTO users(name,name_key,salt,hash,role) VALUES(?,?,?,?,'owner')",
                        (OWNER_NAME, OWNER_NAME.casefold(), OWNER_SALT, OWNER_HASH))


def decode_photo(data_url):
    """Принимает только JPEG, который подготовил браузер."""
    if not data_url:
        return None
    prefix = "data:image/jpeg;base64,"
    if not data_url.startswith(prefix):
        raise ValueError("photo")
    raw = base64.b64decode(data_url[len(prefix):], validate=True)
    if not raw.startswith(b"\xff\xd8\xff") or len(raw) > 2 * 1024 * 1024:
        raise ValueError("photo")
    return raw


def esc(value):
    return html.escape(str(value), quote=True)


class Redirect(Exception):
    def __init__(self, path, message=""):
        self.path = path + (("&" if "?" in path else "?") + "m=" + message if message else "")


# ---------------------------------------------------------------- веб-сервер
class App(BaseHTTPRequestHandler):
    timeout = 30

    def t(self, key):
        return I18N[self.lang].get(key, key)

    def prepare(self, con):
        self.con = con
        try:
            jar = SimpleCookie(self.headers.get("Cookie", ""))
        except CookieError:
            jar = SimpleCookie()
        cookies = {k: v.value for k, v in jar.items()}
        self.new_cookies = []
        self.lang = cookies.get("lang") if cookies.get("lang") in LANGS else "ru"
        self.theme = "dark" if cookies.get("theme") == "dark" else "light"
        self.csrf = cookies.get("csrf", "")
        if not re.fullmatch(r"[0-9a-f]{32}", self.csrf):
            self.csrf = secrets.token_hex(16)
            self.cookie("csrf", self.csrf)
        self.token = cookies.get("sid", "")
        self.user = con.execute(
            "SELECT u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token=? AND s.expires>?",
            (self.token, time.time())).fetchone()
        url = urlsplit(self.path)
        self.route = url.path
        self.query = {k: v[0] for k, v in parse_qs(url.query).items()}

    def cookie(self, name, value, age=31536000):
        extra = "; Secure" if SECURE else ""
        self.new_cookies.append(f"{name}={value}; Path=/; Max-Age={age}; HttpOnly; SameSite=Lax{extra}")

    def reply(self, body=b"", status=200, kind="text/html; charset=utf-8", location=None):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Cache-Control", "no-store")
        if location:
            self.send_header("Location", location)
        for c in getattr(self, "new_cookies", []):
            self.send_header("Set-Cookie", c)
        self.end_headers()
        self.wfile.write(body)

    # ---- кусочки HTML
    def form(self, action, inner, confirm=False):
        attr = f' data-confirm="{esc(self.t("confirm"))}"' if confirm else ""
        return (f'<form method="post" action="{action}"{attr}>'
                f'<input type="hidden" name="csrf" value="{self.csrf}">{inner}</form>')

    def button(self, action, label, cls="", confirm=False, **fields):
        hidden = "".join(f'<input type="hidden" name="{k}" value="{esc(v)}">' for k, v in fields.items())
        return self.form(action, f'{hidden}<button class="{cls}">{esc(label)}</button>', confirm)

    def field(self, name, label, kind="text"):
        limit = 20 if name == "name" else 128
        return (f'<label class="note">{esc(self.t(label))}</label>'
                f'<input name="{name}" type="{kind}" maxlength="{limit}" required>')

    def page(self, content, leaflet=False):
        names = {"ru": "Русский", "en": "English", "kk": "Qaraqalpaqsha"}
        switches = self.button("/prefs", "☀️" if self.theme == "dark" else "🌙", "gray",
                               theme="light" if self.theme == "dark" else "dark")
        switches += "".join(self.button("/prefs", label, "" if code == self.lang else "gray", lang=code)
                            for code, label in names.items())
        nav = ""
        if self.user:
            nav = f'<p class="note"><b>{esc(self.user["name"])}</b> · {esc(self.t(self.user["role"]))}</p>'
            nav += f'<div class="bar"><a class="btn" href="/">{esc(self.t("home"))}</a>'
            nav += f'<a class="btn" href="/profile">{esc(self.t("profile"))}</a>'
            if self.user["role"] != "user":
                nav += f'<a class="btn" href="/admin">{esc(self.t("panel"))}</a>'
            nav += self.button("/logout", self.t("logout"), "gray") + "</div>"
        key = "m_" + self.query.get("m", "")
        toast = f'<div class="toast">{esc(self.t(key))}</div>' if key in I18N["ru"] else ""
        lib = "https://cdnjs.cloudflare.com/ajax/libs/leaflet/1.9.4/leaflet"
        head = f'<link rel="stylesheet" href="{lib}.min.css">' if leaflet else ""
        script = f'<script src="{lib}.min.js"></script>' if leaflet else ""
        doc = f"""<!DOCTYPE html><html lang="{'kaa' if self.lang == 'kk' else self.lang}" data-theme="{self.theme}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(self.t('title'))}</title>{head}<style>{CSS}</style></head>
<body><header>{esc(self.t('title'))}</header><main><div class="bar">{switches}</div>{nav}{toast}{content}</main>
{script}<script>{JS}</script></body></html>"""
        self.reply(doc.encode())

    def banner(self):
        picture = ('<img src="/banner.jpg" alt="">' if (BASE / "cleanup.jpg").is_file()
                   else '<div class="big">🌳🧹♻️</div>')
        return f'<div class="banner">{picture}<div>{esc(self.t("banner"))}</div></div>'

    def welcome(self):
        login = self.field("name", "name") + self.field("password", "password", "password")
        signup = login + self.field("password2", "repeat", "password")
        self.page(self.banner() + f'<p>{esc(self.t("welcome"))}</p>'
                  f'<div class="panel"><b>{esc(self.t("login"))}</b>'
                  + self.form("/login", login + "<button>" + esc(self.t("login")) + "</button>")
                  + f'</div><div class="panel"><b>{esc(self.t("register"))}</b>'
                  + self.form("/register", signup + "<button>" + esc(self.t("register")) + "</button>")
                  + "</div>")

    def reports(self, where="", args=(), limit=""):
        return self.con.execute(
            "SELECT r.id,r.created,r.lat,r.lon,r.type,r.description,r.done,r.photo IS NOT NULL AS has_photo,"
            "u.name AS author FROM reports r LEFT JOIN users u ON u.id=r.user_id "
            f"{where} ORDER BY r.id DESC {limit}", args).fetchall()

    def helper_names(self, report_id):
        return [x["name"] for x in self.con.execute(
            "SELECT u.name FROM helpers h JOIN users u ON u.id=h.user_id WHERE report_id=?", (report_id,))]

    def card(self, r, back="/"):
        pic = (f'<a href="/photo/{r["id"]}"><img class="thumb" src="/photo/{r["id"]}" alt=""></a>'
               if r["has_photo"] else f'<div class="thumb">{esc(self.t("no_photo"))}</div>')
        state = "done" if r["done"] else "sent"
        names = self.helper_names(r["id"])
        helping = f'<div>🤝 {esc(self.t("helpers"))} ({len(names)}): {esc(", ".join(names))}</div>' if names else ""
        acts = ""
        if not r["done"]:
            acts += self.button("/help", self.t("help"), "orange", id=r["id"], back=back)
        if self.user["role"] != "user":
            if not r["done"]:
                acts += self.button("/clean", self.t("mark"), id=r["id"], back=back)
            acts += self.button("/delete", self.t("delete"), "red", True, id=r["id"], back=back)
        return (f'<div class="card">{pic}<div class="info"><b>{esc(self.t("ty%d" % r["type"]))}</b>'
                f'<div>{r["lat"]:.5f}, {r["lon"]:.5f}</div><div>{esc(r["description"] or self.t("no_desc"))}</div>'
                f'<div>{esc(r["created"])} · {esc(r["author"] or self.t("guest"))} '
                f'<span class="st-{state}">{esc(self.t(state))}</span></div>{helping}</div>'
                f'<div class="acts">{acts}</div></div>')

    def stats(self):
        total, done = self.con.execute("SELECT COUNT(*), COALESCE(SUM(done),0) FROM reports").fetchone()
        return self.metrics([(total, "total"), (total - done, "sent"), (done, "done")])

    def metrics(self, items):
        return '<div class="metrics">' + "".join(
            f"<div><b>{n}</b>{esc(self.t(k))}</div>" for n, k in items) + "</div>"

    # ---- страницы
    def home(self):
        options = f'<option value="">{esc(self.t("type_ph"))}</option>' + "".join(
            f'<option value="{i}">{esc(self.t("ty%d" % i))}</option>' for i in range(7))
        inner = f"""<select name="type" required>{options}</select>
<input name="desc" maxlength="500" placeholder="{esc(self.t('desc'))}">
<div id="pick" class="map" data-error="{esc(self.t('m_geo_fail'))}"></div>
<button type="button" id="locate" class="gray">📍 {esc(self.t('my_loc'))}</button>
<div class="note" id="coords">{esc(self.t('pick_hint'))}</div>
<input type="hidden" name="lat" id="lat"><input type="hidden" name="lon" id="lon">
<label class="note">{esc(self.t('photo'))}</label>
<input type="file" accept="image/*" data-target="photo" data-error="{esc(self.t('m_photo'))}">
<input type="hidden" name="photo" id="photo"><img id="preview" alt="" hidden>
<button type="submit">{esc(self.t('send'))}</button>"""
        chosen = self.query.get("f", "all")
        tabs = "".join(f'<a class="btn {"" if k == chosen else "gray"}" href="/?f={k}">{esc(self.t(k))}</a>'
                       for k in ("all", "sent", "done"))
        where = {"sent": "WHERE r.done=0", "done": "WHERE r.done=1"}.get(chosen, "")
        back = "/?f=" + (chosen if chosen in ("sent", "done") else "all")
        cards = "".join(self.card(r, back) for r in self.reports(where, limit="LIMIT 100"))
        self.page(self.banner() + f'<div class="panel">{self.form("/report", inner)}</div>'
                  f'<p><a class="btn" href="/map">🗺️ {esc(self.t("trashmap"))}</a></p>{self.stats()}'
                  f'<p></p><div class="bar">{tabs}</div>'
                  + (cards or f'<p class="note">{esc(self.t("empty"))}</p>'), leaflet=True)

    def map_page(self):
        chosen = self.query.get("f", "all")
        where = {"sent": "WHERE r.done=0", "done": "WHERE r.done=1"}.get(chosen, "")
        points = [{
            "lat": r["lat"], "lon": r["lon"], "done": bool(r["done"]),
            "photo": f'/photo/{r["id"]}' if r["has_photo"] else "",
            "lines": [self.t("ty%d" % r["type"]), r["description"] or self.t("no_desc"),
                      f'{r["created"]} · {r["author"] or self.t("guest")}',
                      self.t("done" if r["done"] else "sent")],
        } for r in self.reports(where)]
        data = json.dumps(points, ensure_ascii=False).replace("<", "\\u003c")
        tabs = "".join(f'<a class="btn {"" if k == chosen else "gray"}" href="/map?f={k}">{esc(self.t(k))}</a>'
                       for k in ("all", "sent", "done"))
        self.page(f'<div class="bar">{tabs}</div><div id="trashmap" class="map tall"></div>'
                  f'<script type="application/json" id="points">{data}</script>', leaflet=True)

    def profile(self):
        u = self.user
        mine = self.reports("WHERE r.user_id=?", (u["id"],))
        helped = self.con.execute("SELECT COUNT(*) FROM helpers WHERE user_id=?", (u["id"],)).fetchone()[0]
        avatar = (f'<img class="avatar" src="/avatar/{u["id"]}" alt="">' if u["avatar"]
                  else '<div class="avatar">👤</div>')
        upload = (f'<input type="file" accept="image/*" data-target="avatar" data-error="{esc(self.t("m_photo"))}" required>'
                  f'<input type="hidden" name="avatar" id="avatar"><button type="submit">{esc(self.t("avatar"))}</button>')
        body = (f'<div class="panel">{avatar}{self.form("/avatar", upload)}</div>'
                + self.metrics([(len(mine), "my_reports"), (sum(r["done"] for r in mine), "done"), (helped, "helped")]))
        if u["role"] == "user":
            inner = self.field("name", "name") + f'<button>{esc(self.t("rename"))}</button>'
            body += f'<p></p><div class="panel">{self.form("/rename", inner)}</div>'
        inner = (self.field("old", "cur_pass", "password") + self.field("password", "password", "password")
                 + self.field("password2", "repeat", "password") + f'<button class="gray">{esc(self.t("chpass"))}</button>')
        body += f'<p></p><div class="panel">{self.form("/password", inner)}</div><b>{esc(self.t("recent"))}</b><p></p>'
        body += "".join(self.card(r, "/profile") for r in mine[:8]) or f'<p class="note">{esc(self.t("empty"))}</p>'
        self.page(body)

    def admin(self):
        self.require("admin", "owner")
        rows = ""
        for u in self.con.execute("SELECT id,name,role FROM users ORDER BY role,name"):
            remove = ""
            if self.user["role"] == "owner" and u["role"] == "admin":
                remove = self.button("/admin/delete", self.t("delete"), "red", True, id=u["id"])
            rows += f'<div class="row"><span>{esc(u["name"])} <span class="note">{esc(self.t(u["role"]))}</span></span>{remove}</div>'
        body = self.stats() + f'<p></p><div class="panel"><b>{esc(self.t("users"))}</b>{rows}</div>'
        if self.user["role"] == "owner":
            inner = (self.field("name", "name") + self.field("password", "password", "password")
                     + self.field("password2", "repeat", "password") + f'<button>{esc(self.t("add_admin"))}</button>')
            body += f'<div class="panel">{self.form("/admin/add", inner)}</div>'
        body += f'<b>{esc(self.t("posts"))}</b><p></p>'
        body += "".join(self.card(r, "/admin") for r in self.reports(limit="LIMIT 30"))
        self.page(body)

    def image(self, table, column, number):
        row = self.con.execute(f"SELECT {column} FROM {table} WHERE id=?", (number,)).fetchone()
        if not row or not row[0]:
            return self.reply(b"Not found", 404, "text/plain")
        self.reply(row[0], kind="image/jpeg")

    # ---- действия
    def require(self, *roles):
        if not self.user or (roles and self.user["role"] not in roles):
            raise Redirect("/", "denied")

    def start_session(self, user_id):
        token = secrets.token_urlsafe(32)
        self.con.execute("DELETE FROM sessions WHERE expires<?", (time.time(),))
        self.con.execute("INSERT INTO sessions VALUES(?,?,?)",
                         (token, user_id, time.time() + SESSION_DAYS * 86400))
        self.cookie("sid", token, SESSION_DAYS * 86400)

    def valid_name(self, name, back, own_id=0):
        if not 1 <= len(name) <= 20:
            raise Redirect(back, "name")
        reserved = name.casefold() in ("гость", "guest", "meyman")
        if reserved or self.con.execute("SELECT 1 FROM users WHERE name_key=? AND id<>?",
                                        (name.casefold(), own_id)).fetchone():
            raise Redirect(back, "taken")

    def valid_password(self, data, back):
        password = data.get("password", "")
        if not 4 <= len(password) <= 128:
            raise Redirect(back, "short")
        if password != data.get("password2"):
            raise Redirect(back, "mismatch")
        return password

    def create_user(self, data, role, back):
        name = data.get("name", "").strip()
        self.valid_name(name, back)
        salt, digest = hash_password(self.valid_password(data, back))
        try:
            return self.con.execute("INSERT INTO users(name,name_key,salt,hash,role) VALUES(?,?,?,?,?)",
                                    (name, name.casefold(), salt, digest, role)).lastrowid
        except sqlite3.IntegrityError:
            raise Redirect(back, "taken")

    def action(self, data):
        route = self.route
        if route == "/prefs":
            if data.get("lang") in LANGS:
                self.cookie("lang", data["lang"])
            if data.get("theme") in ("light", "dark"):
                self.cookie("theme", data["theme"])
            ref = urlsplit(self.headers.get("Referer", "/")).path
            raise Redirect(ref if ref in ("/", "/map", "/profile", "/admin") else "/")
        if route == "/login":
            ip = self.client_address[0]
            recent = [x for x in FAILS.get(ip, []) if x > time.time() - 60]
            if len(recent) >= 10:
                raise Redirect("/", "wait")
            u = self.con.execute("SELECT * FROM users WHERE name_key=?",
                                 (data.get("name", "").strip().casefold(),)).fetchone()
            if not u or not check_password(data.get("password", ""), u["salt"], u["hash"]):
                FAILS[ip] = recent + [time.time()]
                raise Redirect("/", "bad_login")
            self.start_session(u["id"])
            raise Redirect("/", "saved")
        if route == "/register":
            self.start_session(self.create_user(data, "user", "/"))
            raise Redirect("/", "saved")

        self.require()
        uid = self.user["id"]
        back = data.get("back", "/")
        if back not in ("/", "/?f=all", "/?f=sent", "/?f=done", "/profile", "/admin"):
            back = "/"
        number = int(data["id"]) if re.fullmatch(r"\d{1,12}", data.get("id", "")) else 0

        if route == "/logout":
            self.con.execute("DELETE FROM sessions WHERE token=?", (self.token,))
            self.cookie("sid", "", 0)
            raise Redirect("/")
        if route == "/report":
            if data.get("type") not in [str(i) for i in range(7)]:
                raise Redirect("/", "type")
            try:
                lat, lon = float(data.get("lat", "")), float(data.get("lon", ""))
                if not (-90 <= lat <= 90 and -180 <= lon <= 180):
                    raise ValueError
            except ValueError:
                raise Redirect("/", "geo")
            try:
                photo = decode_photo(data.get("photo"))
            except ValueError:
                raise Redirect("/", "photo")
            self.con.execute(
                "INSERT INTO reports(created,lat,lon,type,description,photo,user_id) VALUES(?,?,?,?,?,?,?)",
                (time.strftime("%d.%m.%Y %H:%M"), lat, lon, int(data["type"]),
                 data.get("desc", "").strip()[:500], photo, uid))
            raise Redirect("/", "sent")
        if route == "/help":
            self.con.execute("INSERT OR IGNORE INTO helpers SELECT id,? FROM reports WHERE id=? AND done=0",
                             (uid, number))
            raise Redirect(back, "helping")
        if route == "/clean":
            self.require("admin", "owner")
            self.con.execute("UPDATE reports SET done=1 WHERE id=?", (number,))
            raise Redirect(back, "cleaned")
        if route == "/delete":
            self.require("admin", "owner")
            self.con.execute("DELETE FROM reports WHERE id=?", (number,))
            raise Redirect(back, "saved")
        if route == "/avatar":
            try:
                photo = decode_photo(data.get("avatar"))
            except ValueError:
                photo = None
            if not photo:
                raise Redirect("/profile", "photo")
            self.con.execute("UPDATE users SET avatar=? WHERE id=?", (photo, uid))
            raise Redirect("/profile", "saved")
        if route == "/rename":
            self.require("user")
            name = data.get("name", "").strip()
            self.valid_name(name, "/profile", uid)
            self.con.execute("UPDATE users SET name=?,name_key=? WHERE id=?", (name, name.casefold(), uid))
            raise Redirect("/profile", "saved")
        if route == "/password":
            if not check_password(data.get("old", ""), self.user["salt"], self.user["hash"]):
                raise Redirect("/profile", "cur")
            salt, digest = hash_password(self.valid_password(data, "/profile"))
            self.con.execute("UPDATE users SET salt=?,hash=? WHERE id=?", (salt, digest, uid))
            self.con.execute("DELETE FROM sessions WHERE user_id=? AND token<>?", (uid, self.token))
            raise Redirect("/profile", "saved")
        if route == "/admin/add":
            self.require("owner")
            self.create_user(data, "admin", "/admin")
            raise Redirect("/admin", "saved")
        if route == "/admin/delete":
            self.require("owner")
            self.con.execute("DELETE FROM users WHERE id=? AND role='admin'", (number,))
            raise Redirect("/admin", "saved")
        self.reply(b"Not found", 404, "text/plain")

    def do_GET(self):
        with closing(db()) as con, con:
            self.prepare(con)
            if self.route == "/banner.jpg" and (BASE / "cleanup.jpg").is_file():
                return self.reply((BASE / "cleanup.jpg").read_bytes(), kind="image/jpeg")
            if not self.user:
                if self.route == "/":
                    return self.welcome()
                return self.reply(status=303, location="/")
            match = re.fullmatch(r"/(photo|avatar)/(\d{1,12})", self.route)
            if match:
                table, column = ("reports", "photo") if match[1] == "photo" else ("users", "avatar")
                return self.image(table, column, int(match[2]))
            pages = {"/": self.home, "/map": self.map_page, "/profile": self.profile, "/admin": self.admin}
            if self.route not in pages:
                return self.reply(b"Not found", 404, "text/plain")
            try:
                pages[self.route]()
            except Redirect as r:
                self.reply(status=303, location=r.path)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", ""))
        except ValueError:
            return self.reply(b"Bad request", 400, "text/plain")
        if not 0 <= length <= MAX_BODY:
            return self.reply(b"Too large", 413, "text/plain")
        raw = self.rfile.read(length).decode("utf-8", "replace")
        data = {k: v[0] for k, v in parse_qs(raw).items()}
        with closing(db()) as con, con:
            self.prepare(con)
            if not hmac.compare_digest(data.get("csrf", "").encode(), self.csrf.encode()):
                return self.reply(b"Forbidden: reload the page", 403, "text/plain")
            try:
                self.action(data)
            except Redirect as r:
                self.reply(status=303, location=r.path)


if __name__ == "__main__":
    init_db()
    print(f"Чистый город: http://localhost:{PORT}  (Ctrl+C — остановить)")
    try:
        ThreadingHTTPServer((HOST, PORT), App).serve_forever()
    except KeyboardInterrupt:
        print("\nСервер остановлен.")
