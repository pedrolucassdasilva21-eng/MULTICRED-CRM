import os, csv, io, secrets, hmac, hashlib
from datetime import datetime, date, timedelta
from flask import Flask, request, redirect, session, render_template_string, abort, Response
from werkzeug.security import generate_password_hash, check_password_hash
import psycopg
from psycopg.rows import dict_row
app=Flask(__name__); app.secret_key=os.environ['SECRET_KEY']; app.config.update(SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.getenv('HTTPS','1')=='1')
def db(): return psycopg.connect(os.environ['DATABASE_URL'],row_factory=dict_row)
SCHEMA='''CREATE TABLE IF NOT EXISTS users(id serial primary key,name text not null,email text unique not null,password text not null,role text not null check(role in ('admin','supervisor','seller')),goal numeric default 0,adgoal integer default 20);
CREATE TABLE IF NOT EXISTS clients(id serial primary key,name text not null,phone text not null unique,owner integer references users(id),product text,source text,stage text default 'Novo lead',value numeric default 0,created timestamptz default now(),closed timestamptz);
CREATE TABLE IF NOT EXISTS events(id serial primary key,client integer references clients(id),actor integer references users(id),kind text,note text,created timestamptz default now());
CREATE TABLE IF NOT EXISTS ads(id serial primary key,actor integer references users(id),channel text,quantity integer check(quantity>0),proof text,created timestamptz default now());
CREATE TABLE IF NOT EXISTS tasks(id serial primary key,actor integer references users(id),note text,due timestamp,done boolean default false);'''
def init():
 with db() as c:
  c.execute(SCHEMA); c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo bytea"); c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo_type text"); c.execute("INSERT INTO users(name,email,password,role) VALUES (%s,%s,%s,'admin') ON CONFLICT(email) DO NOTHING",('Administrador',os.environ['ADMIN_EMAIL'].lower(),generate_password_hash(os.environ['ADMIN_PASSWORD'])))
@app.before_request
def guard():
 if request.endpoint=='wa_webhook': return
 if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
 if request.method=='POST' and request.form.get('csrf')!=session['csrf']: abort(403)
def user(c):
 u=c.execute('SELECT * FROM users WHERE id=%s',(session.get('uid'),)).fetchone()
 if not u: abort(403)
 return u
def allowed(u,cl): return u['role']!='seller' or cl['owner']==u['id']
STAGES=['Novo lead','Primeiro contato','Qualificação','Simulação enviada','Negociação','Contrato enviado','Venda concluída','Venda perdida','Sem retorno','Cancelado']
HTML='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MULTICRED | Gestão comercial</title><style>
*{box-sizing:border-box}body{margin:0;background:#f1f4f9;color:#192b43;font:15px system-ui,sans-serif}aside{position:fixed;inset:0 auto 0 0;width:245px;background:#101d31;color:#fff;padding:28px 20px;overflow:auto} .brand{font-size:24px;font-weight:850;letter-spacing:1px;color:#e2bf69}.eyebrow{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:#aab8cc}nav{display:grid;gap:7px;margin:36px 0}nav a{padding:12px;border-radius:8px;color:#dbe4f0;text-decoration:none}nav a.active,nav a:hover{background:#263b55;color:#f5d88c}main{margin-left:245px;padding:30px;max-width:1700px}header{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:24px}h1{font-size:27px;margin:0}h2{font-size:20px;margin:0 0 18px}h3{font-size:15px}section{background:white;border:1px solid #e1e7ef;border-radius:15px;padding:22px;margin-bottom:20px;overflow:auto;box-shadow:0 4px 18px #15243a08}input,select,button{font:inherit;padding:10px 12px;border:1px solid #cbd5e1;border-radi
.ranking-board{background:#101d31;color:#fff;padding:25px;border-radius:16px}.ranking-board h2,.ranking-board strong{color:#e2bf69}.ranking-board small{color:#c4d0df}.podium{display:flex;align-items:flex-end;justify-content:center;gap:12px;margin:24px 0}.podium-item{flex:1;text-align:center;min-width:0;overflow-wrap:anywhere}.avatar{width:72px;height:72px;border-radius:50%;object-fit:cover;border:3px solid #e2bf69;background:#263b55}.avatar-wrap{position:relative;display:inline-grid;place-items:center;width:72px;height:72px;border-radius:50%;background:#263b55;color:#e2bf69;font-size:28px}.avatar-wrap img{position:absolute;inset:0}.podium-base{margin-top:10px;border-radius:8px 8px 0 0;color:#101d31;font-size:26px;font-weight:bold;display:grid;place-items:center}.ranking-board .rank{border-color:#35465e;flex-wrap:wrap}.ranking-board .bar{background:#35465e;margin:6px 0}.ranking-board .rank-info{flex:1;min-width:120px}.ranking-board .rank .avatar-wrap,.ranking-board .rank .avatar{width:4
def page(body,u=None,**kw): return render_template_string(HTML,u=u,admin_email=os.environ['ADMIN_EMAIL'].lower(),csrf=session['csrf'],body=render_template_string(body,u=u,csrf=session['csrf'],**kw))
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  with db() as c: u=c.execute('SELECT * FROM users WHERE email=%s',(request.form['email'].lower(),)).fetchone()
  if u and check_password_hash(u['password'],request.form['password']): session.clear();session['uid']=u['id'];return redirect('/')
 return page('<section><h2>Entrar</h2><form method=post><input type=hidden name=csrf value="{{csrf}}"><p>Acesse sua área de trabalho comercial.</p><input name=email type=email required placeholder="Seu e-mail" aria-label="E-mail" autocomplete=username><input name=password type=password required placeholder="Sua senha" aria-label="Senha" autocomplete=current-password><button>Entrar no CRM</button></form></section>')
@app.post('/logout')
def logout(): session.clear();return redirect('/login')
@app.get('/')
def home():
 if not session.get('uid'): return redirect('/login')
 with db() as c:
  u=user(c); sellers=c.execute("SELECT id,name,role,goal,adgoal FROM users WHERE %s='admin' OR (role='seller' AND %s='supervisor') OR id=%s ORDER BY name",(u['role'],u['role'],u['id'])).fetchall(); sellers=[s for s in sellers if u['role']!='seller' or s['id']==u['id']]; ids=[s['id'] for s in sellers]; clients=c.execute('SELECT clients.*,users.name seller FROM clients JOIN users ON owner=users.id WHERE owner=ANY(%s) ORDER BY clients.id DESC',(ids,)).fetchall(); period=request.args.get('period','month'); order=request.args.get('order','volume'); order=order if order in ('volume','sales') else 'volume'; start=date.today()-timedelta(days={'day':0,'week':6,'month':date.today().day-1,'year':date.today().timetuple().tm_yday-1}.get(period,0)); stats=[]
  for s in sellers:
   e=c.execute("SELECT kind,count(*) n FROM events WHERE actor=%s AND created >= %s GROUP BY kind",(s['id'],start)).fetchall(); counts={x['kind']:x['n'] for x in e}; ads=c.execute('SELECT coalesce(sum(quantity),0) n FROM ads WHERE actor=%s AND created >= %s',(s['id'],start)).fetchone()['n']; sales=c.execute("SELECT count(*) n,coalesce(sum(value),0) v FROM clients WHERE owner=%s AND stage='Venda concluída' AND closed >= %s",(s['id'],start)).fetchone(); stats.append(dict(s,leads=counts.get('lead',0),att=counts.get('attendance',0),cad=counts.get('registration',0),ads=ads,calls=counts.get('call',0),sales=sales['n'],volume=sales['v']))
  tasks=c.execute('SELECT * FROM tasks WHERE actor=%s ORDER BY due',(u['id'],)).fetchall()
 return page(DASH,u,clients=clients,sellers=sellers,stats=stats,ranking=sorted((s for s in stats if s['role']=='seller'),key=lambda s:(-s[order],-s['sales' if order=='volume' else 'volume'],s['name'].casefold(),s['id'])) if u['role']=='admin' else [],tasks=tasks,stages=STAGES,period=period,order=order)
@app.post('/action')
def action():
 f=request.form; a=f['action']
 with db() as c:
  u=user(c); uid=u['id']; role=u['role']
  def owner():
   x=int(f.get('owner',uid)); target=c.execute('SELECT role FROM users WHERE id=%s',(x,)).fetchone()
   if not target or (x!=uid and (role=='seller' or (target['role']!='seller' and role!='admin'))): abort(403)
   return x
  def add(name,phone,product,source,x):
   phone=''.join(filter(str.isdigit,phone)); phone=('55'+phone) if len(phone) in (10,11) else phone
   if not name.strip() or len(phone)<10: return
   row=c.execute('INSERT INTO clients(name,phone,owner,product,source) VALUES(%s,%s,%s,%s,%s) ON CONFLICT(phone) DO NOTHING RETURNING id',(name,phone,x,product,source)).fetchone()
   if row:
    for k in ['lead','registration']: c.execute('INSERT INTO events(client,actor,kind) VALUES(%s,%s,%s)',(row['id'],x,k))
  if a=='client': add(f['name'],f['phone'],f['product'],f['source'],owner())
  elif a=='import':
   if role=='seller': abort(403)
   x=owner(); data=request.files['file'].read(2000000).decode('utf-8-sig'); dialect=csv.Sniffer().sniff(data[:2048],delimiters=',;');
   for r in csv.DictReader(io.StringIO(data),dialect=dialect): add(r['nome'],r['telefone'],r.get('produto','Outros'),r.get('origem','Importação'),x)
  elif a in ['stage','attendance','transfer']:
   cl=c.execute('SELECT * FROM clients WHERE id=%s FOR UPDATE',(int(f['client']),)).fetchone()
   if not cl or not allowed(u,cl): abort(403)
   if a=='stage':
    if f['stage'] not in STAGES: abort(400)
    v=float(f['value']);
    if not 0<=v<=1e10: abort(400)
    c.execute("UPDATE clients SET stage=%s,value=%s,closed=CASE WHEN %s='Venda concluída' THEN coalesce(closed,now()) ELSE NULL END WHERE id=%s",(f['stage'],v,f['stage'],cl['id']))
    c.execute('INSERT INTO events(client,actor,kind,note) VALUES(%s,%s,%s,%s)',(cl['id'],uid,'stage',f['stage']))
   elif a=='attendance': c.execute('INSERT INTO events(client,actor,kind,note) VALUES(%s,%s,%s,%s)',(cl['id'],uid,'attendance',f['note']))
   else:
    if role=='seller': abort(403)
    x=owner(); c.execute('UPDATE clients SET owner=%s WHERE id=%s',(x,cl['id'])); c.execute("INSERT INTO events(client,actor,kind) VALUES(%s,%s,'lead')",(cl['id'],x))
  elif a=='call':
   try: quantity=int(f['quantity'])
   except (ValueError,KeyError): abort(400)
   if not 1<=quantity<=500: abort(400)
   c.execute("INSERT INTO events(actor,kind,note) SELECT %s,'call',%s FROM generate_series(1,%s)",(uid,f.get('note',''),quantity))
  elif a=='ad': c.execute('INSERT INTO ads(actor,channel,quantity,proof) VALUES(%s,%s,%s,%s)',(uid,f['channel'],int(f['quantity']),f['proof']))
  elif a=='task': c.execute('INSERT INTO tasks(actor,note,due) VALUES(%s,%s,%s)',(uid,f['note'],f['due']))
  elif a=='done': c.execute('UPDATE tasks SET done=true WHERE id=%s AND actor=%s',(int(f['id']),uid))
  elif a=='user':
   if role!='admin' or f['role'] not in ['seller','supervisor'] or len(f['password'])<12: abort(403)
   c.execute('INSERT INTO users(name,email,password,role) VALUES(%s,%s,%s,%s)',(f['name'],f['email'].lower(),generate_password_hash(f['password']),f['role']))
  elif a=='photo':
   if role!='admin': abort(403)
   target=c.execute("SELECT id FROM users WHERE id=%s AND role='seller'",(int(f['owner']),)).fetchone()
   if not target: abort(404)
