import os, csv, io, secrets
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
  c.execute(SCHEMA); c.execute("INSERT INTO users(name,email,password,role) VALUES (%s,%s,%s,'admin') ON CONFLICT(email) DO NOTHING",('Administrador',os.environ['ADMIN_EMAIL'].lower(),generate_password_hash(os.environ['ADMIN_PASSWORD'])))
@app.before_request
def guard():
 if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
 if request.method=='POST' and request.form.get('csrf')!=session['csrf']: abort(403)
def user(c):
 u=c.execute('SELECT * FROM users WHERE id=%s',(session.get('uid'),)).fetchone()
 if not u: abort(403)
 return u
def allowed(u,cl): return u['role']!='seller' or cl['owner']==u['id']
STAGES=['Novo lead','Primeiro contato','Qualificação','Simulação enviada','Negociação','Contrato enviado','Venda concluída','Venda perdida','Sem retorno','Cancelado']
HTML='''<!doctype html><html lang=pt-BR><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1"><title>MULTICRED</title><style>body{background:#101d31;color:#eef2f7;font:15px system-ui;margin:0}header,main{padding:22px;max-width:1200px;margin:auto}h1,h2{color:#dfbc65}section{background:#1b2c45;padding:18px;margin:15px 0;border-radius:12px;overflow:auto}input,select,button{padding:10px;margin:4px;border-radius:6px;border:1px solid #64748b;font:inherit}button{background:#dfbc65;color:#101d31;cursor:pointer}a{color:#dfbc65}table{border-collapse:collapse;width:100%}td,th{text-align:left;padding:10px;border-bottom:1px solid #43516a}form{display:inline}small{color:#b5c3d5}</style><header><h1>MULTICRED</h1>{% if u %}{{u.name}} · {{u.role}} | <a href="/">Painel</a> | <form method=post action=/logout><input type=hidden name=csrf value="{{csrf}}"><button>Sair</button></form>{% endif %}</header><main>{{body|safe}}</main></html>'''
def page(body,u=None,**kw): return render_template_string(HTML,u=u,csrf=session['csrf'],body=render_template_string(body,u=u,csrf=session['csrf'],**kw))
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  with db() as c: u=c.execute('SELECT * FROM users WHERE email=%s',(request.form['email'].lower(),)).fetchone()
  if u and check_password_hash(u['password'],request.form['password']): session.clear();session['uid']=u['id'];return redirect('/')
 return page('<section><h2>Entrar</h2><form method=post><input type=hidden name=csrf value="{{csrf}}"><input name=email type=email required><input name=password type=password required><button>Entrar</button></form></section>')
@app.post('/logout')
def logout(): session.clear();return redirect('/login')
@app.get('/')
def home():
 if not session.get('uid'): return redirect('/login')
 with db() as c:
  u=user(c); sellers=c.execute("SELECT id,name,goal,adgoal FROM users WHERE role='seller' OR id=%s ORDER BY name",(u['id'],)).fetchall(); sellers=[s for s in sellers if u['role']!='seller' or s['id']==u['id']]; ids=[s['id'] for s in sellers]; clients=c.execute('SELECT clients.*,users.name seller FROM clients JOIN users ON owner=users.id WHERE owner=ANY(%s) ORDER BY clients.id DESC',(ids,)).fetchall(); period=request.args.get('period','month'); start=date.today()-timedelta(days={'day':0,'week':6,'month':date.today().day-1,'year':date.today().timetuple().tm_yday-1}.get(period,0)); stats=[]
  for s in sellers:
   e=c.execute("SELECT kind,count(*) n FROM events WHERE actor=%s AND created >= %s GROUP BY kind",(s['id'],start)).fetchall(); counts={x['kind']:x['n'] for x in e}; ads=c.execute('SELECT coalesce(sum(quantity),0) n FROM ads WHERE actor=%s AND created >= %s',(s['id'],start)).fetchone()['n']; sales=c.execute("SELECT count(*) n,coalesce(sum(value),0) v FROM clients WHERE owner=%s AND stage='Venda concluída' AND closed >= %s",(s['id'],start)).fetchone(); stats.append(dict(s,leads=counts.get('lead',0),att=counts.get('attendance',0),cad=counts.get('registration',0),ads=ads,sales=sales['n'],volume=sales['v']))
  tasks=c.execute('SELECT * FROM tasks WHERE actor=%s ORDER BY due',(u['id'],)).fetchall()
 return page(DASH,u,clients=clients,sellers=sellers,stats=stats,ranking=sorted(stats,key=lambda s:s['volume'],reverse=True) if u['role']=='admin' else [],tasks=tasks,stages=STAGES,period=period)
@app.post('/action')
def action():
 f=request.form; a=f['action']
 with db() as c:
  u=user(c); uid=u['id']; role=u['role']
  def owner():
   x=int(f.get('owner',uid)); target=c.execute('SELECT role FROM users WHERE id=%s',(x,)).fetchone()
   if not target or (x!=uid and (role=='seller' or target['role']!='seller')): abort(403)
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
  elif a=='ad': c.execute('INSERT INTO ads(actor,channel,quantity,proof) VALUES(%s,%s,%s,%s)',(uid,f['channel'],int(f['quantity']),f['proof']))
  elif a=='task': c.execute('INSERT INTO tasks(actor,note,due) VALUES(%s,%s,%s)',(uid,f['note'],f['due']))
  elif a=='done': c.execute('UPDATE tasks SET done=true WHERE id=%s AND actor=%s',(int(f['id']),uid))
  elif a=='user':
   if role!='admin' or f['role'] not in ['seller','supervisor'] or len(f['password'])<12: abort(403)
   c.execute('INSERT INTO users(name,email,password,role) VALUES(%s,%s,%s,%s)',(f['name'],f['email'].lower(),generate_password_hash(f['password']),f['role']))
  elif a=='goal':
   if role!='admin': abort(403)
   c.execute('UPDATE users SET goal=%s,adgoal=%s WHERE id=%s',(float(f['goal']),int(f['adgoal']),owner()))
  else: abort(400)
 return redirect('/')
@app.get('/history/<int:id>')
def history(id):
 with db() as c:
  u=user(c); cl=c.execute('SELECT * FROM clients WHERE id=%s',(id,)).fetchone()
  if not cl or not allowed(u,cl): abort(403)
  rows=c.execute('SELECT events.*,users.name FROM events JOIN users ON actor=users.id WHERE client=%s ORDER BY created DESC',(id,)).fetchall()
 return page('<h2>{{cl.name}}</h2>{% for r in rows %}<section>{{r.created}} · {{r.name}} · {{r.kind}} · {{r.note or ""}}</section>{% endfor %}',u,cl=cl,rows=rows)
DASH='''{% macro hidden(a) %}<input type=hidden name=csrf value="{{csrf}}"><input type=hidden name=action value="{{a}}">{% endmacro %}{% macro owners() %}<select name=owner>{% for s in sellers %}<option value={{s.id}}>{{s.name}}</option>{% endfor %}</select>{% endmacro %}
<section><h2>Produtividade</h2><form method=get><select name=period>{% for k,v in [('day','Hoje'),('week','Últimos 7 dias'),('month','Mês'),('year','Ano')] %}<option value={{k}} {% if period==k %}selected{% endif %}>{{v}}</option>{% endfor %}</select><button>Filtrar</button></form><table><tr>{% for h in ['Vendedor','Leads','Atendimentos','Anúncios','Cadastros','Fechamentos','Crédito (R$)','Meta (R$)'] %}<th>{{h}}</th>{% endfor %}</tr>{% for s in stats %}<tr><td>{{s.name}}</td><td>{{s.leads}}</td><td>{{s.att}}</td><td>{{s.ads}}</td><td>{{s.cad}}</td><td>{{s.sales}}</td><td>{{s.volume}}</td><td>{{s.goal}}</td></tr>{% endfor %}</table></section>
{% if u.role=='admin' %}<section><h2>Ranking exclusivo do administrador</h2>{% for s in ranking %}<p>{{loop.index}}º · {{s.name}} — R$ {{s.volume}} · {{s.sales}} vendas</p>{% endfor %}<h2>Criar usuário</h2><form method=post action=/action>{{hidden('user')}}<input name=name placeholder=Nome required><input name=email type=email required placeholder=Email><input name=password type=password minlength=12 required placeholder="Senha inicial"><select name=role><option value=seller>Vendedor</option><option value=supervisor>Supervisor</option></select><button>Criar</button></form><h2>Metas</h2><form method=post action=/action>{{hidden('goal')}}{{owners()}}<input name=goal type=number min=0 required placeholder="Meta mensal em R$"><input name=adgoal type=number min=0 required placeholder="Anúncios por dia"><button>Salvar</button></form></section>{% endif %}
<section><h2>Novo cliente / lead</h2><form method=post action=/action>{{hidden('client')}}<input name=name required placeholder=Nome><input name=phone required placeholder=WhatsApp><select name=product><option>Consórcio imóvel</option><option>Consórcio automóvel</option><option>Outros</option></select><input name=source placeholder=Origem>{{owners()}}<button>Cadastrar</button></form>{% if u.role!='seller' %}<h3>Importar Excel salvo como CSV</h3><form method=post action=/action enctype=multipart/form-data>{{hidden('import')}}{{owners()}}<input type=file name=file accept=.csv required><button>Importar</button></form>{% endif %}</section>
<section><h2>Carteira e funil</h2><input id=search placeholder="Pesquisar cliente" oninput="document.querySelectorAll('.client').forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(this.value.toLowerCase()))">{% for stage in stages %}<h3>{{stage}}</h3>{% for cl in clients if cl.stage==stage %}<article class=client><p><b>{{cl.name}}</b> · {{cl.seller}} · {{cl.product}} · {{cl.source}} · <a href="https://wa.me/{{cl.phone}}" target=_blank rel=noopener>WhatsApp</a> · <a href="/history/{{cl.id}}">Histórico</a></p><form method=post action=/action>{{hidden('stage')}}<input type=hidden name=client value={{cl.id}}><select name=stage>{% for s in stages %}<option {% if s==cl.stage %}selected{% endif %}>{{s}}</option>{% endfor %}</select><input name=value type=number min=0 step=.01 value={{cl.value}}><button>Atualizar</button></form><form method=post action=/action>{{hidden('attendance')}}<input type=hidden name=client value={{cl.id}}><input name=note required placeholder="Resumo do atendimento"><button>Registrar atendimento</button></form>{% if u.role!='seller' %}<form method=post action=/action>{{hidden('transfer')}}<input type=hidden name=client value={{cl.id}}>{{owners()}}<button>Transferir lead</button></form>{% endif %}</article>{% endfor %}{% endfor %}</section>
<section><h2>Anúncios</h2><p>Meta diária: {{u.adgoal}}</p><form method=post action=/action>{{hidden('ad')}}<select name=channel>{% for x in ['Facebook Marketplace','Grupos Facebook','Instagram','OLX','WhatsApp','Outros'] %}<option>{{x}}</option>{% endfor %}</select><input name=quantity type=number min=1 required placeholder=Quantidade><input name=proof placeholder="Link ou referência"><button>Registrar</button></form></section>
<section><h2>Agenda pessoal</h2><form method=post action=/action>{{hidden('task')}}<input name=note required placeholder=Compromisso><input name=due type=datetime-local required><button>Agendar</button></form>{% for t in tasks %}<p>{{t.due}} · {{t.note}} {% if t.done %}✓{% else %}<form method=post action=/action>{{hidden('done')}}<input type=hidden name=id value={{t.id}}><button>Concluir</button></form>{% endif %}</p>{% endfor %}</section>'''
if __name__=='__main__': init();app.run(host='0.0.0.0',port=8000)
