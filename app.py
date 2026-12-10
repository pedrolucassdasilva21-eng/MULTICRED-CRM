import os, csv, io, secrets, hmac, hashlib, json
from zoneinfo import ZoneInfo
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
  c.execute(SCHEMA); c.execute(EXTRA_SCHEMA); c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo bytea"); c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo_type text"); c.execute("INSERT INTO users(name,email,password,role) VALUES (%s,%s,%s,'admin') ON CONFLICT(email) DO NOTHING",('Administrador',os.environ['ADMIN_EMAIL'].lower(),generate_password_hash(os.environ['ADMIN_PASSWORD'])))
@app.before_request
def guard():
 if request.endpoint=='wa_webhook': return
 if 'csrf' not in session: session['csrf']=secrets.token_hex(24)
 if request.method=='POST' and request.form.get('csrf')!=session['csrf']: abort(403)
def user(c):
 u=c.execute('SELECT * FROM users WHERE id=%s',(session.get('uid'),)).fetchone()
 if not u or not u['active']: abort(403)
 return u
def allowed(u,cl): return u['role']!='seller' or cl['owner']==u['id']
STAGES=['Novo lead','Primeiro contato','Qualificação','Simulação enviada','Negociação','Contrato enviado','Venda concluída','Venda perdida','Sem retorno','Cancelado']
HTML='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MULTICRED | Gestão comercial</title><style>
*{box-sizing:border-box}body{margin:0;background:#f1f4f9;color:#192b43;font:15px system-ui,sans-serif}aside{position:fixed;inset:0 auto 0 0;width:245px;background:#101d31;color:#fff;padding:28px 20px;overflow:auto} .brand{font-size:24px;font-weight:850;letter-spacing:1px;color:#e2bf69}.eyebrow{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:#aab8cc}nav{display:grid;gap:7px;margin:36px 0}nav a{padding:12px;border-radius:8px;color:#dbe4f0;text-decoration:none}nav a.active,nav a:hover{background:#263b55;color:#f5d88c}main{margin-left:245px;padding:30px;max-width:1700px}header{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:24px}h1{font-size:27px;margin:0}h2{font-size:20px;margin:0 0 18px}h3{font-size:15px}section{background:white;border:1px solid #e1e7ef;border-radius:15px;padding:22px;margin-bottom:20px;overflow:auto;box-shadow:0 4px 18px #15243a08}input,select,button{font:inherit;padding:10px 12px;border:1px solid #cbd5e1;border-radius:8px;max-width:100%;margin:4px}input,select{background:#f8fafc;color:#192b43}button{background:#142942;color:white;border:0;font-weight:650;cursor:pointer}button:hover{background:#36516e}a{color:#245c83}table{border-collapse:collapse;width:100%;white-space:nowrap}td,th{text-align:left;padding:13px;border-bottom:1px solid #e5eaf0}th{font-size:12px;color:#65758a;background:#f5f7fa}form{display:inline}small{color:#65758a}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:14px;margin-bottom:22px}.metric{background:#fff;border:1px solid #e1e7ef;border-top:4px solid #c9a34f;padding:20px;border-radius:12px}.metric b{display:block;font-size:24px;margin-top:9px;overflow-wrap:anywhere}.metric span{color:#65758a;font-size:12px}.board{display:flex;gap:14px;overflow:auto;padding-bottom:12px}.lane{flex:0 0 310px;background:#edf1f6;border-radius:12px;padding:12px}.lane h3{margin:4px 0 14px}.client{background:white;padding:13px;border-radius:10px;margin-bottom:10px;border:1px solid #dce4ee}.client form{display:flex;flex-wrap:wrap}.client input,.client select{min-width:0;width:100%;margin:4px 0}.client p{line-height:1.6}.client button{font-size:12px}.rank{display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid #e5eaf0}.rank strong{color:#a27b26}.bar{height:9px;background:#e7edf4;border-radius:8px;overflow:hidden;margin:7px 0 14px}.bar i{display:block;height:100%;background:#c9a34f}.login{min-height:100vh;display:grid;place-items:center;background:#101d31;padding:20px}.login main{margin:0;width:min(440px,100%);padding:0}.login section{padding:32px}.login input,.login button{display:block;width:100%;margin:12px 0}.login .brand{margin-bottom:25px}.profile{font-size:13px;color:#65758a}.logout{background:#263b55;width:100%;margin:0}.view[hidden],.client[hidden]{display:none!important}@media(max-width:760px){aside{position:static;width:100%;padding:16px}nav{display:flex;overflow:auto;margin:16px 0;white-space:nowrap}nav a{padding:9px}main{margin:0;padding:16px}header{align-items:flex-start}section{padding:15px}.logout{width:auto}.metric b{font-size:20px}}
.ranking-board{background:#101d31;color:#fff;padding:25px;border-radius:16px}.ranking-board h2,.ranking-board strong{color:#e2bf69}.ranking-board small{color:#c4d0df}.podium{display:flex;align-items:flex-end;justify-content:center;gap:12px;margin:24px 0}.podium-item{flex:1;text-align:center;min-width:0;overflow-wrap:anywhere}.avatar{width:72px;height:72px;border-radius:50%;object-fit:cover;border:3px solid #e2bf69;background:#263b55}.avatar-wrap{position:relative;display:inline-grid;place-items:center;width:72px;height:72px;border-radius:50%;background:#263b55;color:#e2bf69;font-size:28px}.avatar-wrap img{position:absolute;inset:0}.podium-base{margin-top:10px;border-radius:8px 8px 0 0;color:#101d31;font-size:26px;font-weight:bold;display:grid;place-items:center}.ranking-board .rank{border-color:#35465e;flex-wrap:wrap}.ranking-board .bar{background:#35465e;margin:6px 0}.ranking-board .rank-info{flex:1;min-width:120px}.ranking-board .rank .avatar-wrap,.ranking-board .rank .avatar{width:46px;height:46px}.ranking-board input{max-width:210px}.ranking-board button{background:#e2bf69;color:#101d31}.ranking-board .rank-value{text-align:right}.ranking-board .total{padding-top:20px}.ranking-board .total b{font-size:26px;color:#e2bf69}</style><body class="{{ 'login' if not u else '' }}">{% if u %}<aside><div class="brand">MULTICRED</div><div class="eyebrow">Gestão comercial</div><nav><a href="/#painel" data-nav="painel">▦ &nbsp; Painel</a><a href="/produtividade">Produtividade diária</a>{% if u.role!='seller' %}<a href="/supervisao">Atendimentos de supervisão</a>{% endif %}{% if u.role=='admin' %}<a href="/funcionarios">Gerenciar funcionários</a>{% endif %}<a href="/#clientes" data-nav="clientes">＋ &nbsp; Clientes e leads</a><a href="/#funil" data-nav="funil">▤ &nbsp; Funil de vendas</a><a href="/#anuncios" data-nav="anuncios">◈ &nbsp; Anúncios</a><a href="/#ligacoes" data-nav="ligacoes">☎ &nbsp; Ligações</a><a href="/#agenda" data-nav="agenda">□ &nbsp; Agenda</a>{% if u.role=='admin' %}{% if u.email|lower == admin_email %}<a href="/leads-whatsapp">Leads WhatsApp</a>{% endif %}<a href="/simulador">⌂ &nbsp; Simulador Imobiliário</a><a href="/#ranking" data-nav="ranking">★ &nbsp; Ranking</a><a href="/#equipe" data-nav="equipe">◎ &nbsp; Equipe e metas</a>{% endif %}<a href="/alertas">◷ &nbsp; Alertas</a>{% if u.role=='admin' %}<a href="/inteligencia">▥ &nbsp; Inteligência gerencial</a>{% endif %}</nav><form method=post action=/logout><input type=hidden name=csrf value="{{csrf}}"><button class=logout>Sair</button></form></aside>{% endif %}<main>{% if u %}<header><div><div class=eyebrow style="color:#65758a">MULTICRED / Workspace</div><h1 id=heading>Gestão comercial</h1></div><div class=profile>{{u.name}} · {{ {'admin':'Administrador','seller':'Vendedor','supervisor':'Supervisor'}[u.role] }}</div></header>{% else %}<div class=brand>MULTICRED</div>{% endif %}{{body|safe}}</main><script>function show(){let views=[...document.querySelectorAll('.view')];if(!views.length)return;let id=location.hash.slice(1)||sessionStorage.getItem('mcview')||'painel';if(!views.some(v=>v.id===id))id='painel';views.forEach(v=>v.hidden=v.id!==id);document.querySelectorAll('[data-nav]').forEach(a=>a.classList.toggle('active',a.dataset.nav===id));sessionStorage.setItem('mcview',id);document.getElementById('heading').textContent=views.find(v=>v.id===id).dataset.title}window.addEventListener('hashchange',show);show();setInterval(()=>{let r=document.getElementById("ranking");if(r&&!r.hidden&&!document.hidden&&!Array.from(r.querySelectorAll("input[type=file]")).some(x=>x.files.length)&&!r.contains(document.activeElement))location.reload()},30000);</script></body></html>'''
def page(body,u=None,**kw): return render_template_string(HTML,u=u,admin_email=os.environ['ADMIN_EMAIL'].lower(),csrf=session['csrf'],body=render_template_string(body,u=u,csrf=session['csrf'],**kw))
@app.route('/login',methods=['GET','POST'])
def login():
 if request.method=='POST':
  with db() as c: u=c.execute('SELECT * FROM users WHERE email=%s',(request.form['email'].lower(),)).fetchone()
  if u and u['active'] and check_password_hash(u['password'],request.form['password']): session.clear();session['uid']=u['id'];return redirect('/')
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
 return page(DASH,u,clients=clients,sellers=sellers,stats=stats,ranking=sorted((s for s in stats if s['role']=='seller'),key=lambda s:(-s[order],-s['sales' if order=='volume' else 'volume'],s['name'].casefold(),s['id'])) if u['role']=='admin' else [],tasks=tasks,stages=STAGES,restricted=RESTRICTED,period=period,order=order)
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
  if a=='client': add(f['name'],f['phone'],'',f['source'],owner())
  elif a=='import':
   if role=='seller': abort(403)
   x=owner(); data=request.files['file'].read(2000000).decode('utf-8-sig'); dialect=csv.Sniffer().sniff(data[:2048],delimiters=',;');
   for r in csv.DictReader(io.StringIO(data),dialect=dialect): add(r['nome'],r['telefone'],r.get('produto','Outros'),r.get('origem','Importação'),x)
  elif a in ['stage','attendance','transfer']:
   cl=c.execute('SELECT * FROM clients WHERE id=%s FOR UPDATE',(int(f['client']),)).fetchone()
   if not cl or not allowed(u,cl): abort(403)
   if a=='stage':
    if f['stage'] not in STAGES: abort(400)
    if role=='seller' and f['stage'] in ('Simulação enviada','Contrato enviado','Venda concluída','Venda perdida'): abort(403)
    v=float(cl['value'] or 0);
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
   upload=request.files.get('photo')
   if not upload: abort(400)
   data=upload.read(2000001)
   if len(data)>2000000: abort(413)
   if data.startswith(b'\xff\xd8\xff'): mime='image/jpeg'
   elif data.startswith(b'\x89PNG\r\n\x1a\n'): mime='image/png'
   elif data[:4]==b'RIFF' and data[8:12]==b'WEBP': mime='image/webp'
   else: abort(400)
   c.execute('UPDATE users SET photo=%s,photo_type=%s WHERE id=%s',(data,mime,target['id']))
   return redirect('/#ranking')
  elif a=='goal':
   if role!='admin': abort(403)
   c.execute('UPDATE users SET goal=%s,adgoal=%s WHERE id=%s',(float(f['goal']),int(f['adgoal']),owner()))
  else: abort(400)
 return redirect('/')
@app.get('/ranking/photo/<int:id>')
def ranking_photo(id):
 with db() as c:
  u=user(c)
  if u['role']!='admin': abort(403)
  row=c.execute("SELECT photo,photo_type FROM users WHERE id=%s AND role='seller'",(id,)).fetchone()
  if not row or not row['photo']: abort(404)
  return Response(bytes(row['photo']),mimetype=row['photo_type'],headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff'})
@app.get('/history/<int:id>')
def history(id):
 with db() as c:
  u=user(c); cl=c.execute('SELECT * FROM clients WHERE id=%s',(id,)).fetchone()
  if not cl or not allowed(u,cl): abort(403)
  rows=c.execute("SELECT events.*,users.name FROM events JOIN users ON actor=users.id WHERE client=%s AND (kind NOT IN ('supervision','supervision_edit') OR %s='admin' OR (%s='supervisor' AND actor=%s)) ORDER BY created DESC",(id,u['role'],u['role'],u['id'])).fetchall()
 return page('<h2>{{cl.name}}</h2>{% for r in rows %}<section>{{r.created}} · {{r.name}} · {{r.kind}} · {{r.note or ""}}</section>{% endfor %}',u,cl=cl,rows=rows)
DASH='''{% macro hidden(a) %}<input type=hidden name=csrf value="{{csrf}}"><input type=hidden name=action value="{{a}}">{% endmacro %}{% macro owners() %}<select name=owner>{% for s in sellers %}<option value={{s.id}} {% if s.id==u.id %}selected{% endif %}>{{s.name}}</option>{% endfor %}</select>{% endmacro %}
<div class=view id=painel data-title="Painel de produtividade">{% if u.role=='admin' %}<div class=cards>{% for label,field in [('Leads recebidos','leads'),('Atendimentos','att'),('Anúncios','ads'),('Ligações','calls'),('Vendas concluídas','sales'),('Crédito (R$)','volume')] %}<div class=metric><span>{{label}}</span><b>{{stats|sum(attribute=field)}}</b></div>{% endfor %}</div><section><h2>Produtividade</h2><form method=get><select name=period>{% for k,v in [('day','Hoje'),('week','Últimos 7 dias'),('month','Mês'),('year','Ano')] %}<option value={{k}} {% if period==k %}selected{% endif %}>{{v}}</option>{% endfor %}</select><button>Filtrar</button></form><table><tr>{% for h in ['Usuário','Perfil','Leads','Atendimentos','Anúncios','Ligações','Cadastros','Fechamentos','Crédito (R$)','Meta (R$)'] %}<th>{{h}}</th>{% endfor %}</tr>{% for s in stats %}<tr><td>{{s.name}}</td><td>{{ {'admin':'Administrador','supervisor':'Supervisor','seller':'Vendedor'}[s.role] }}</td><td>{{s.leads}}</td><td>{{s.att}}</td><td>{{s.ads}}</td><td>{{s.calls}}</td><td>{{s.cad}}</td><td>{{s.sales}}</td><td>{{s.volume}}</td><td>{{s.goal}}</td></tr>{% endfor %}</table></section><section><h2>Crédito por usuário</h2>{% set total=stats|sum(attribute="volume") %}{% for s in stats %}<small>{{s.name}} · R$ {{s.volume}}</small><div class=bar><i style="width:{{ (100*s.volume/total) if total else 0 }}%"></i></div>{% endfor %}</section>{% else %}<section><h2>Área de trabalho</h2><a href="/produtividade">Acessar produtividade e metas</a></section>{% endif %}</div>
{% if u.role=='admin' %}<div class=view id=ranking data-title=Ranking><section class="ranking-board"><h2>MULTICRED · Ranking comercial</h2><small>Exclusivo do administrador · Atualizado ao carregar a página</small><form method=get action="/#ranking"><select name=period>{% for k,v in [('day','Hoje'),('week','Últimos 7 dias'),('month','Mês'),('year','Ano')] %}<option value={{k}} {% if period==k %}selected{% endif %}>{{v}}</option>{% endfor %}</select><select name=order><option value=volume {% if order=='volume' %}selected{% endif %}>Volume de crédito</option><option value=sales {% if order=='sales' %}selected{% endif %}>Quantidade de vendas</option></select><button>Filtrar / atualizar</button></form>{% macro avatar(s) %}<span class=avatar-wrap>{{s.name[:1]|upper}}<img class=avatar src="/ranking/photo/{{s.id}}" alt="" onerror="this.remove()"></span>{% endmacro %}{% macro money(v) %}R$ {{ ('{:,.2f}'.format(v)).replace(',','@').replace('.',',').replace('@','.') }}{% endmacro %}<div class=podium>{% for i in [1,0,2] if i < ranking|length %}{% set s=ranking[i] %}<div class=podium-item><h3>{{'🏆' if i==0 else ('2º' if i==1 else '3º')}}</h3>{{avatar(s)}}<p><b>{{s.name}}</b></p><strong>{{money(s.volume)}}</strong><p>{{s.sales}} vendas</p><div class=podium-base style="height:{{[105,75,50][i]}}px;background:{{['#e2bf69','#bfc9d5','#bc875a'][i]}}">{{i+1}}º</div></div>{% endfor %}</div>{% set peak=ranking[0][order] if ranking else 0 %}{% for s in ranking %}<div class=rank><strong>{{loop.index}}º</strong>{{avatar(s)}}<div class=rank-info><b>{{s.name}}</b><div class=bar><i style="width:{{100*s[order]/peak if peak else 0}}%"></i></div><small>{{s.sales}} vendas · {% if period=='month' and s.goal and s.goal>0 %}{{'%.1f'|format(100*s.volume/s.goal)}}% da meta mensal{% else %}Meta mensal: {{money(s.goal or 0)}}{% endif %}</small></div><strong class=rank-value>{{money(s.volume)}}</strong><form method=post action=/action enctype=multipart/form-data>{{hidden('photo')}}<input type=hidden name=owner value={{s.id}}><input type=file name=photo accept="image/jpeg,image/png,image/webp" required aria-label="Foto de {{s.name}}"><button>Salvar foto</button></form></div>{% else %}<p>Nenhum vendedor cadastrado.</p>{% endfor %}<div class=total><small>VOLUME TOTAL DE CRÉDITO DOS VENDEDORES</small><br><b>{{money(ranking|sum(attribute='volume'))}}</b><p>{{ranking|sum(attribute='sales')}} vendas concluídas</p></div></section></div><div class=view id=equipe data-title="Equipe e metas"><section><h2>Criar usuário</h2><form method=post action=/action>{{hidden('user')}}<input name=name placeholder=Nome required><input name=email type=email required placeholder=Email><input name=password type=password minlength=12 required placeholder="Senha inicial"><select name=role><option value=seller>Vendedor</option><option value=supervisor>Supervisor</option></select><button>Criar</button></form><h2>Metas</h2><form method=post action=/action>{{hidden('goal')}}{{owners()}}<input name=goal type=number min=0 required placeholder="Meta mensal em R$"><input name=adgoal type=number min=0 required placeholder="Anúncios por dia"><button>Salvar</button></form></section></div>{% endif %}
<div class=view id=clientes data-title="Clientes e leads"><section><h2>Novo cliente / lead</h2><form method=post action=/action>{{hidden('client')}}<input name=name required placeholder=Nome><input name=phone required placeholder=WhatsApp><input name=source placeholder=Origem>{{owners()}}<button>Cadastrar</button></form>{% if u.role!='seller' %}<h3>Importar Excel salvo como CSV</h3><form method=post action=/action enctype=multipart/form-data>{{hidden('import')}}{{owners()}}<input type=file name=file accept=.csv required><button>Importar</button></form>{% endif %}</section></div>
<div class=view id=funil data-title="Funil de vendas"><section><h2>Carteira e funil</h2><input id=search placeholder="Pesquisar cliente" oninput="document.querySelectorAll('.client').forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(this.value.toLowerCase()))"><div class=board>{% for stage in stages %}<div class=lane><h3>{{stage}} · {{clients|selectattr("stage","equalto",stage)|list|length}}</h3>{% for cl in clients if cl.stage==stage %}<article class=client><p><b>{{cl.name}}</b> · {{cl.seller}} · {{cl.source}} · <a href="https://wa.me/{{cl.phone}}" target=_blank rel=noopener>WhatsApp</a> · <a href="/history/{{cl.id}}">Histórico</a> · <a href="/cliente/{{cl.id}}/editar">Editar cadastro</a></p><form method=post action=/action>{{hidden('stage')}}<input type=hidden name=client value={{cl.id}}><select name=stage>{% for s in stages %}{% if u.role!='seller' or s not in restricted %}<option {% if s==cl.stage %}selected{% endif %}>{{s}}</option>{% endif %}{% endfor %}</select><button>Atualizar</button></form><form method=post action=/action>{{hidden('attendance')}}<input type=hidden name=client value={{cl.id}}><input name=note required placeholder="Resumo do atendimento"><button>Registrar atendimento</button></form>{% if u.role!='seller' %}<form method=post action=/action>{{hidden('transfer')}}<input type=hidden name=client value={{cl.id}}>{{owners()}}<button>Transferir lead</button></form>{% endif %}</article>{% endfor %}</div>{% endfor %}</div></section></div>
<div class=view id=anuncios data-title=Anúncios><section><h2>Anúncios</h2><p>Meta diária: {{u.adgoal}}</p><form method=post action=/action>{{hidden('ad')}}<select name=channel>{% for x in ['Facebook Marketplace','Grupos Facebook','Instagram','OLX','WhatsApp','Outros'] %}<option>{{x}}</option>{% endfor %}</select><input name=quantity type=number min=1 required placeholder=Quantidade><input name=proof placeholder="Link ou referência"><button>Registrar</button></form></section></div>
<div class=view id=ligacoes data-title="Ligações"><section><h2>Registrar ligações realizadas</h2><p>Informe somente as novas ligações, sem repetir registros anteriores.</p><form method=post action=/action>{{hidden('call')}}<input name=quantity type=number min=1 max=500 required placeholder=Quantidade><input name=note placeholder="Observação opcional"><button>Registrar ligações</button></form></section></div><div class=view id=agenda data-title="Agenda pessoal"><section><h2>Agenda pessoal</h2><form method=post action=/action>{{hidden('task')}}<input name=note required placeholder=Compromisso><input name=due type=datetime-local required><button>Agendar</button></form>{% for t in tasks %}<p>{{t.due}} · {{t.note}} {% if t.done %}✓{% else %}<form method=post action=/action>{{hidden('done')}}<input type=hidden name=id value={{t.id}}><button>Concluir</button></form>{% endif %}</p>{% endfor %}</section></div>'''

@app.get('/alertas')
def alertas():
 with db() as c:
  u=user(c)
  rows=c.execute("""SELECT cl.*, us.name seller, EXTRACT(EPOCH FROM (now()-coalesce((SELECT max(e.created) FROM events e WHERE e.client=cl.id AND e.kind='attendance'),cl.created)))/3600 hours FROM clients cl LEFT JOIN users us ON us.id=cl.owner WHERE cl.stage NOT IN ('Venda concluída','Venda perdida','Cancelado') AND (%s='admin' OR cl.owner=%s OR (%s='supervisor' AND us.role='seller')) ORDER BY hours DESC""",(u['role'],u['id'],u['role'])).fetchall()
  tasks=c.execute("""SELECT t.*,us.name seller FROM tasks t JOIN users us ON us.id=t.actor WHERE NOT t.done AND t.due < current_date+1 AND (%s='admin' OR t.actor=%s OR (%s='supervisor' AND us.role='seller')) ORDER BY t.due""",(u['role'],u['id'],u['role'])).fetchall()
 return page(ALERTS,u,rows=rows,tasks=tasks)
ALERTS='''<h2>Central de alertas</h2><section><p>Tempo desde o último atendimento registrado no CRM (ou cadastro). Não monitora mensagens do WhatsApp.</p><div class="cards">{% for lo,hi in [(24,48),(48,72),(72,99999999)] %}<section><strong>{{lo}}h{% if lo==72 %}+{% endif %}</strong><h2>{{rows|selectattr('hours','ge',lo)|selectattr('hours','lt',hi)|list|length}}</h2></section>{% endfor %}</div></section><section><h2>Clientes que precisam de retorno</h2><table><tr><th>Cliente</th><th>Responsável</th><th>Etapa</th><th>Horas</th><th>Ação</th></tr>{% for r in rows if r.hours>=24 or r.stage=='Novo lead' %}<tr><td>{{r.name}}</td><td>{{r.seller}}</td><td>{{r.stage}}</td><td>{{r.hours|int}}</td><td><a href="https://wa.me/{{r.phone}}" target="_blank" rel="noopener">WhatsApp</a> · <a href="/history/{{r.id}}">Histórico</a></td></tr>{% else %}<tr><td colspan="5">Nenhum alerta.</td></tr>{% endfor %}</table></section><section><h2>Agenda: pendências até hoje</h2>{% for t in tasks %}<p>{{t.due}} · {{t.seller}} · {{t.note}}</p>{% else %}<p>Nenhuma pendência.</p>{% endfor %}</section>'''
@app.get('/inteligencia')
def inteligencia():
 with db() as c:
  u=user(c)
  if u['role']!='admin': abort(403)
  period=request.args.get('period','month'); today=date.today(); start=today-timedelta(days={'day':0,'week':6,'month':today.day-1}.get(period,today.day-1))
  rows=c.execute("""SELECT us.name,us.goal, (SELECT count(*) FROM clients cl WHERE cl.owner=us.id AND cl.created >= %s) leads, (SELECT count(*) FROM clients cl WHERE cl.owner=us.id AND cl.created >= %s AND cl.stage='Venda concluída') converted, (SELECT count(*) FROM clients cl WHERE cl.owner=us.id AND cl.stage='Venda concluída' AND cl.closed >= %s) sales, (SELECT coalesce(sum(value),0) FROM clients cl WHERE cl.owner=us.id AND cl.stage='Venda concluída' AND cl.closed >= %s) volume, (SELECT count(*) FROM events e WHERE e.actor=us.id AND e.kind='attendance' AND e.created >= %s) att, (SELECT count(*) FROM events e WHERE e.actor=us.id AND e.kind='call' AND e.created >= %s) calls, (SELECT coalesce(sum(value),0) FROM clients cl WHERE cl.owner=us.id AND cl.stage IN ('Negociação','Simulação enviada','Contrato enviado')) potential FROM users us WHERE us.role='seller' ORDER BY us.name""",(start,)*6).fetchall()
  stages=c.execute("SELECT stage,count(*) n FROM clients GROUP BY stage ORDER BY stage").fetchall()
  months=c.execute("SELECT to_char(date_trunc('month',closed),'MM/YYYY') month,sum(value) volume FROM clients WHERE stage='Venda concluída' AND closed >= date_trunc('month',current_date)-interval '5 months' GROUP BY date_trunc('month',closed) ORDER BY date_trunc('month',closed)").fetchall()
 return page(INTEL,u,rows=rows,stages=stages,months=months,period=period)
INTEL='''<h2>Inteligência gerencial</h2><section><form method="get"><select name="period">{% for p,n in [('day','Hoje'),('week','Últimos 7 dias'),('month','Este mês')] %}<option value="{{p}}" {% if period==p %}selected{% endif %}>{{n}}</option>{% endfor %}</select><button>Filtrar</button></form><p>Volume vendido: <strong>R$ {{"%.2f"|format(rows|sum(attribute="volume"))}}</strong> · Vendas: {{rows|sum(attribute="sales")}} · Potencial em negociação: R$ {{"%.2f"|format(rows|sum(attribute="potential"))}}</p><p>Conversão dos leads cadastrados no período: {{"%.1f"|format(100*(rows|sum(attribute="converted"))/(rows|sum(attribute="leads"))) if rows|sum(attribute="leads") else "—"}}%</p></section><section><h2>Produtividade dos vendedores</h2><table><tr><th>Vendedor</th><th>Leads</th><th>Atendimentos</th><th>Ligações</th><th>Vendas</th><th>Volume</th><th>Meta mensal atingida</th></tr>{% for r in rows %}<tr><td>{{r.name}}</td><td>{{r.leads}}</td><td>{{r.att}}</td><td>{{r.calls}}</td><td>{{r.sales}}</td><td>R$ {{"%.2f"|format(r.volume)}}</td><td>{{"%.1f%%"|format(100*r.volume/r.goal) if r.goal and period=='month' else '—'}}</td></tr>{% endfor %}</table></section><section><h2>Funil atual (todos os clientes)</h2>{% for r in stages %}<p>{{r.stage}} · {{r.n}}</p>{% endfor %}</section><section><h2>Produção mensal registrada</h2>{% for r in months %}<p>{{r.month}} · R$ {{"%.2f"|format(r.volume)}}</p>{% else %}<p>Sem vendas registradas.</p>{% endfor %}</section>'''


@app.get('/simulador')
def simulador():
 with db() as c:
  u=user(c)
  if u['role']!='admin': abort(403)
 return Response(page(SIMULADOR,u),headers={'Cache-Control':'private, no-store'})

SIMULADOR = r'''
<style>.simgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}.simgrid label{display:grid;font-size:13px;gap:4px}.simgrid input,.simgrid select{width:100%;margin:0}.bank{border-top:4px solid #c9a34f;padding:12px;border-radius:8px;background:#f5f7fa}.bank h3{font-size:20px}.simnote{color:#77551c}@media print{aside,header,.noprint{display:none!important}main{margin:0;padding:0}section{box-shadow:none;overflow:visible}table{white-space:normal}td,th{padding:5px;font-size:10px}}</style>
<h1>Central de Crédito Imobiliário</h1><p>Área exclusiva do administrador · MULTICRED</p>
<section><h2>Dados do cliente</h2><div class=simgrid id=dados></div></section>
<section><h2>Condições MULTICRED</h2><div class=simgrid id=mc></div><p class=simnote id=aviso></p><button type=button id=auto>Recalcular parcela da tabela</button><p><small>Percentual de entrada negociada é parâmetro comercial editável, não regra da tabela. Carta bruta e crédito líquido devem ser confirmados separadamente; não há aprovação. Consórcio sujeito a contemplação, reajustes e condições contratuais.</small></p></section>
<section><h2>Financiamentos bancários</h2><p>Cenários automáticos com parâmetros ilustrativos pré-configurados, não limites ou taxas oficiais verificadas. Crédito limitado pela renda (30%) quando informada. Sem TR futura ou seguros não informados. A entrada exibida é a mínima estimada; pode superar a disponível. Taxas e limites não verificados, não são cotações oficiais.</p><div id=bancos hidden></div><p>Prazo de referência: 360 meses · SAC · taxas anuais ilustrativas. Os valores são calculados sem preenchimento bancário manual.</p></section>
<section><h2>Comparativo de crédito imobiliário</h2><div style="overflow:auto"><table id=resultado></table></div><p>Projeções nominais sem reajustes futuros. Não constituem aprovação ou oferta oficial. Encargos e seguros variáveis podem alterar o custo. O consórcio não garante acesso imediato ao crédito.</p><button class=noprint onclick="window.print()">Imprimir / salvar PDF</button></section>
<script>
(()=>{const $=id=>document.getElementById(id), fmt=v=>Number.isFinite(v)?v.toLocaleString('pt-BR',{style:'currency',currency:'BRL'}):'—';
function field(root,id,label,type='text',value='',opts=[]){let l=document.createElement('label');l.textContent=label;let x=document.createElement(type==='select'?'select':'input');x.id=id;if(type==='select'){opts.forEach(o=>x.add(new Option(o,o)));}else{x.type=type;if(type==='money'){x.type='text';x.inputMode='decimal';}if(type==='number'){x.min=0;x.step='any';}}x.value=value;l.append(x);$(root).append(l);return x;}
[['nome','Nome completo'],['cpf','CPF'],['nasc','Data de nascimento','date'],['telefone','WhatsApp'],['email','E-mail','email'],['renda','Renda mensal','money'],['familiar','Renda familiar','money'],['profissao','Profissão'],['civil','Estado civil'],['cidade','Cidade / UF']].forEach(a=>field('dados',...a));
[['imovel','Valor do imóvel (base comum do comparativo)','money',200000],['disponivel','Entrada disponível','money',20000],['entrada','Entrada negociada','money',25000],['pct','Entrada negociada (% do crédito, editável)','number',12.5],['credito','Crédito líquido desejado','money',200000],['carta','Carta bruta (uso interno)','money',200000],['plano','Tabela interna','select','Nobre',['Nobre','Mega']],['prazo','Prazo (meses)','number',240],['parcela','Parcela mensal personalizada','money','']].forEach(a=>field('mc',...a));
const banks=['Caixa','Banco do Brasil','Itaú','Sicoob'];banks.forEach((b,i)=>{let d=document.createElement('div');d.className='bank';d.id='bank'+i;let h=document.createElement('h3');h.textContent=b;h.style.color=['#0065a8','#17418a','#d85b00','#00856b'][i];d.append(h);$('bancos').append(d);[['ent','Entrada (R$)','money',20000],['lim','Percentual máximo financiado (cenário)','number',[80,70,80,75][i]],['tax','Juros efetivos anuais (%) — estimativa','number',[11.97,14.42,12.22,10.93][i]],['mes','Prazo (meses)','number',360],['sis','Sistema','select','SAC',['SAC','Price']],['enc','Encargos mensais (R$)','money',0],['tar','Tarifas iniciais (R$)','money',0]].forEach(a=>field(d.id,a[0]+i,...a.slice(1)));});
function parseBR(raw){let v=String(raw).trim().replace(/\s/g,'').replace(/^R\$/,'');if(!v)return NaN;if(/^\d{1,3}(\.\d{3})+(,\d+)?$/.test(v))v=v.replace(/\./g,'').replace(',','.');else if(/^\d+(,\d+)?$/.test(v))v=v.replace(',','.');else if(!/^\d+\.\d{1,2}$/.test(v))return NaN;return Number(v);}
const money=v=>v.toLocaleString('pt-BR',{minimumFractionDigits:2,maximumFractionDigits:2,useGrouping:true});const n=id=>$(id).type==='number'?($(id).value.trim()===''?NaN:Number($(id).value)):parseBR($(id).value), valid=(...a)=>a.every(x=>Number.isFinite(x)&&x>=0), months=x=>Number.isInteger(x)&&x>0&&x<=600;
function tabela(){let c=n('carta');if(!valid(c)||c<150000||c>300000||c%10000!==0){$('aviso').textContent='Carta fora dos valores publicados (150 a 300 mil, de 10 em 10 mil). Informe parcela manualmente.';$('parcela').value='';return;}let mega=$('plano').value==='Mega';$('parcela').value=money(c*(mega?.004974:.005176));$('aviso').textContent='Referência de parcela da tabela, não cálculo de liberação. Primeiras parcelas e condições após contemplação devem ser confirmadas. Prazo alterado não recalcula contrato.';}; $('auto').onclick=()=>{tabela();render();};
function render(){let v=n('imovel'),e=n('entrada'),p=n('parcela'),t=n('prazo'),r=n('familiar')||n('renda'),cr=n('credito');let rows=[['MULTICRED',e,cr,p,p,t,valid(e,p)&&months(t)?e+p*t:NaN]];banks.forEach((b,i)=>{let en=n('ent'+i),a=n('tax'+i),m=n('mes'+i),enc=n('enc'+i),tar=n('tar'+i),f=v-en,first=NaN,last=NaN,total=NaN;if(valid(v,en,a,enc,tar,f)&&months(m)&&a<=100){let j=Math.pow(1+a/100,1/12)-1;if($('sis'+i).value==='SAC'){first=f/m+f*j+enc;last=f/m+f/m*j+enc;total=en+tar+f+j*f*(m+1)/2+enc*m;}else{first=last=(j?f*j/(-Math.expm1(-m*Math.log1p(j))):f/m)+enc;total=en+tar+first*m;}}rows.push([b,en,f,first,last,m,total,a]);});let table=$('resultado');table.replaceChildren();let tr=table.insertRow();['Instituição','Entrada','Falta para entrada','Crédito','Parcela inicial*','Parcela final*','Prazo (meses)','Total estimado','Juros efetivos a.a.','% renda inicial'].forEach(h=>{let th=document.createElement('th');th.textContent=h;tr.append(th)});rows.forEach(a=>{let tr=table.insertRow();[a[0],fmt(a[1]),fmt(Math.max(0,a[1]-n('disponivel'))),fmt(a[2]),fmt(a[3]),fmt(a[4]),months(a[5])?a[5]:'—',fmt(a[6]),Number.isFinite(a[7])?a[7].toLocaleString('pt-BR',{maximumFractionDigits:2})+'%':'Não se aplica',r>0&&Number.isFinite(a[3])?(100*a[3]/r).toFixed(1)+'%':'—'].forEach(v=>tr.insertCell().textContent=v)});let tr2=table.insertRow();let td=tr2.insertCell();td.colSpan=10;td.textContent='* MULTICRED: parcela manual constante usada apenas para cenário ilustrativo; não representa primeira ou última parcela contratual. Diferença de entrada: '+fmt(e-n('disponivel'));}
function bankAuto(){let v=n('imovel'),r=n('familiar')||n('renda');banks.forEach((b,i)=>{let m=n('mes'+i),a=n('tax'+i),lim=n('lim'+i),enc=n('enc'+i);if(!valid(v,a,lim,enc)||!months(m)||lim>100||a>100)return;let j=Math.pow(1+a/100,1/12)-1;let factor=$('sis'+i).value==='SAC'?1/m+j:(j?j/(-Math.expm1(-m*Math.log1p(j))):1/m);let cap=v*lim/100;if(r>0)cap=Math.min(cap,Math.max(0,(r*.3-enc)/factor));$('ent'+i).value=money(Math.min(v,Math.max(0,v-cap)));});}
function mcAuto(){let cr=n('credito'),pct=n('pct');if(valid(cr,pct)&&pct<=100)$('entrada').value=money(cr*pct/100);tabela();}
document.querySelectorAll('#mc input,#mc select,#bancos input,#bancos select,#dados input').forEach(x=>x.addEventListener('input',()=>{if(x.id==='imovel'){$('credito').value=x.value;$('carta').value=x.value;mcAuto();}if(x.id==='credito'){$('carta').value=x.value;$('imovel').value=x.value;mcAuto();bankAuto();}if(['pct','carta','plano'].includes(x.id))mcAuto();if(x.id==='entrada'&&n('credito')>0&&valid(n('entrada')))$('pct').value=(100*n('entrada')/n('credito')).toFixed(4);if(['imovel','disponivel','renda','familiar'].includes(x.id)||/^(lim|tax|mes|sis|enc)\d$/.test(x.id))bankAuto();render();}));mcAuto();bankAuto();render();})();
</script>
'''

WA_SCHEMA = '''CREATE TABLE IF NOT EXISTS wa_contacts(phone text PRIMARY KEY, first_seen timestamptz DEFAULT now());
CREATE TABLE IF NOT EXISTS wa_leads(phone text PRIMARY KEY, name text NOT NULL);
CREATE TABLE IF NOT EXISTS wa_entries(message_id text PRIMARY KEY, phone text REFERENCES wa_leads(phone), recurring boolean NOT NULL, ad_id text, click_id text UNIQUE, message text, created timestamptz DEFAULT now(), seen boolean DEFAULT false);'''

def wa_admin(c):
 u=user(c)
 if u['role']!='admin' or u['email'].lower()!=os.environ['ADMIN_EMAIL'].lower(): abort(403)
 return u

@app.route('/webhook/whatsapp',methods=['GET','POST'])
def wa_webhook():
 if request.method=='GET':
  token=os.getenv('WA_VERIFY_TOKEN')
  if token and request.args.get('hub.mode')=='subscribe' and secrets.compare_digest(request.args.get('hub.verify_token',''),token): return Response(request.args.get('hub.challenge',''),mimetype='text/plain')
  abort(403)
 secret=os.getenv('WA_APP_SECRET'); number=os.getenv('WA_PHONE_NUMBER_ID')
 if not secret or not number: abort(503)
 raw=request.get_data(); expected='sha256='+hmac.new(secret.encode(),raw,hashlib.sha256).hexdigest()
 signature=request.headers.get('X-Hub-Signature-256','')
 if not secrets.compare_digest(signature,expected):
  app.logger.warning("WhatsApp: assinatura %s", "invalida" if signature else "ausente")
  abort(403)
 data=request.get_json(silent=True) or {}
 if data.get('object')!='whatsapp_business_account': return 'OK'
 with db() as c:
  c.execute(WA_SCHEMA)
  for entry in data.get('entry',[]):
   for change in entry.get('changes',[]):
    v=change.get('value',{})
    if str(v.get('metadata',{}).get('phone_number_id',''))!=number: continue
    names={x.get('wa_id'):x.get('profile',{}).get('name') for x in v.get('contacts',[])}
    for m in v.get('messages',[]):
     phone=str(m.get('from','')); mid=m.get('id')
     if not phone.isdigit() or not 10<=len(phone)<=15 or not mid: continue
     c.execute('SELECT pg_advisory_xact_lock(hashtext(%s))',(phone,))
     old=c.execute('SELECT 1 FROM wa_contacts WHERE phone=%s',(phone,)).fetchone() or c.execute('SELECT 1 FROM clients WHERE phone=%s',(phone,)).fetchone()
     c.execute('INSERT INTO wa_contacts(phone) VALUES(%s) ON CONFLICT DO NOTHING',(phone,))
     r=m.get('referral') or {}
     if r.get('source_type')!='ad' or not r.get('source_id'): continue
     click=r.get('ctwa_clid') or None
     if c.execute('SELECT 1 FROM wa_entries WHERE message_id=%s OR click_id=%s',(mid,click)).fetchone(): continue
     name=names.get(phone) or phone
     c.execute('INSERT INTO wa_leads(phone,name) VALUES(%s,%s) ON CONFLICT(phone) DO UPDATE SET name=excluded.name',(phone,name))
     c.execute('INSERT INTO wa_entries(message_id,phone,recurring,ad_id,click_id,message) VALUES(%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING',(mid,phone,bool(old),str(r['source_id']),click,(m.get('text') or {}).get('body') or '['+str(m.get('type','mensagem'))+']'))
 return 'OK'

@app.route('/leads-whatsapp',methods=['GET','POST'])
def wa_panel():
 with db() as c:
  u=wa_admin(c); c.execute(WA_SCHEMA)
  if request.method=='POST':
   c.execute('UPDATE wa_entries SET seen=true WHERE message_id=%s',(request.form.get('message_id'),)); return redirect('/leads-whatsapp')
  rows=c.execute('SELECT e.*,l.name,(SELECT count(*) FROM wa_entries x WHERE x.phone=e.phone) visits FROM wa_entries e JOIN wa_leads l USING(phone) ORDER BY e.created DESC LIMIT 500').fetchall()
 return Response(page(WA_HTML,u,rows=rows),headers={'Cache-Control':'private, no-store'})

WA_HTML='''<h2>Leads WhatsApp · Administrativo</h2><section><h2>{{rows|rejectattr('seen')|list|length}} notificações não lidas</h2><p>Somente contatos com referência de anúncio. Histórico anterior não importado pode aparecer como novo.</p><a href="/leads-whatsapp">Atualizar</a></section>{% for r in rows %}<section><h3>{{'Lead recorrente' if r.recurring else 'Novo lead'}} {% if not r.seen %} · Não lido{% endif %}</h3><b>{{r.name}}</b> · {{r.phone}}<p>{{r.message}}</p><p>Meta Ads · Anúncio {{r.ad_id}} · {{r.created}} · {{r.visits}} entrada(s)</p><a href="https://wa.me/{{r.phone}}" target="_blank" rel="noopener">Abrir WhatsApp</a>{% if not r.seen %}<form method="post"><input type="hidden" name="csrf" value="{{csrf}}"><input type="hidden" name="message_id" value="{{r.message_id}}"><button>Marcar como lido</button></form>{% endif %}</section>{% else %}<section>Nenhum lead de anúncio recebido.</section>{% endfor %}<script>setTimeout(()=>{if(!document.hidden)location.reload()},30000)</script>'''

EXTRA_SCHEMA="""ALTER TABLE users ADD COLUMN IF NOT EXISTS active boolean NOT NULL DEFAULT true;
ALTER TABLE clients ADD COLUMN IF NOT EXISTS notes text DEFAULT '';
ALTER TABLE clients ADD COLUMN IF NOT EXISTS next_return date;
CREATE TABLE IF NOT EXISTS daily_work(actor integer REFERENCES users(id), day date, sources jsonb NOT NULL, calls integer NOT NULL, answered integer NOT NULL, ads integer NOT NULL, appointments integer NOT NULL, PRIMARY KEY(actor,day));
CREATE TABLE IF NOT EXISTS supervision(id serial PRIMARY KEY, actor integer REFERENCES users(id), client integer REFERENCES clients(id), owner integer REFERENCES users(id), attended timestamp NOT NULL, channel text NOT NULL, status text NOT NULL, note text NOT NULL, next_return date, created timestamptz DEFAULT now());"""
RESTRICTED=('Simulação enviada','Contrato enviado','Venda concluída','Venda perdida')
SOURCES=['Facebook Marketplace','Grupos Facebook','Instagram','WhatsApp','Indicação','Lista de prospecção','Outros']
def localday(): return datetime.now(ZoneInfo('America/Sao_Paulo')).date()
def num(key):
 v=request.form.get(key,'0',type=int)
 if v is None or not 0<=v<=100000: abort(400)
 return v
@app.route('/cliente/<int:id>/editar',methods=['GET','POST'])
def edit_client(id):
 with db() as c:
  u=user(c); cl=c.execute('SELECT * FROM clients WHERE id=%s FOR UPDATE',(id,)).fetchone()
  if not cl or not allowed(u,cl): abort(403)
  stages=[x for x in STAGES if u['role']!='seller' or x not in RESTRICTED or x==cl['stage']]
  if request.method=='POST':
   f=request.form; name=f['name'].strip(); phone=''.join(filter(str.isdigit,f['phone'])); phone='55'+phone if len(phone) in (10,11) else phone
   if not name or not 10<=len(phone)<=15 or f['stage'] not in stages: abort(400)
   if c.execute('SELECT id FROM clients WHERE phone=%s AND id<>%s',(phone,id)).fetchone(): return page('<section>Telefone já cadastrado. <a href="/">Voltar</a></section>',u),409
   new=(name,phone,f['source'],f['stage'],f['notes'],f.get('next_return') or None)
   c.execute("UPDATE clients SET name=%s,phone=%s,source=%s,stage=%s,notes=%s,next_return=%s,closed=CASE WHEN %s='Venda concluída' THEN coalesce(closed,now()) ELSE NULL END WHERE id=%s",new+(f['stage'],id))
   c.execute('INSERT INTO events(client,actor,kind,note) VALUES(%s,%s,%s,%s)',(id,u['id'],'edit',json.dumps({'antes':{k:cl[k] for k in ('name','phone','source','stage','notes','next_return')},'depois':new},ensure_ascii=False,default=str)))
   return redirect('/#funil')
 return page('''<section><h2>Editar cliente</h2><form method=post><input type=hidden name=csrf value="{{csrf}}"><label>Nome<input name=name required value="{{cl.name}}"></label><label>WhatsApp<input name=phone required value="{{cl.phone}}"></label><label>Origem<input name=source value="{{cl.source or ''}}"></label><label>Situação<select name=stage>{% for s in stages %}<option {% if s==cl.stage %}selected{% endif %}>{{s}}</option>{% endfor %}</select></label><label>Observações<textarea name=notes>{{cl.notes or ''}}</textarea></label><label>Próximo retorno<input type=date name=next_return value="{{cl.next_return or ''}}"></label><button>Salvar alterações</button></form></section>''',u,cl=cl,stages=stages)
@app.route('/funcionarios',methods=['GET','POST'])
def staff():
 with db() as c:
  u=user(c)
  if u['role']!='admin': abort(403)
  if request.method=='POST':
   f=request.form; target=f.get('id',type=int); role=f['role']; password=f.get('password','')
   if role not in ('seller','supervisor') or (password and len(password)<12) or not f['name'].strip(): abort(400)
   c.execute("UPDATE users SET name=%s,email=%s,role=%s,active=%s WHERE id=%s AND role<>'admin'",(f['name'],f['email'].strip().lower(),role,f.get('active')=='1',target))
   if password: c.execute("UPDATE users SET password=%s WHERE id=%s AND role<>'admin'",(generate_password_hash(password),target))
   return redirect('/funcionarios')
  rows=c.execute("SELECT id,name,email,role,active FROM users WHERE role<>'admin' ORDER BY name").fetchall()
 return page('''<h2>Gerenciar funcionários</h2>{% for r in rows %}<section><form method=post><input type=hidden name=csrf value="{{csrf}}"><input type=hidden name=id value={{r.id}}><label>Nome<input name=name required value="{{r.name}}"></label><label>E-mail<input name=email type=email required value="{{r.email}}"></label><select name=role>{% for k,v in [('seller','Vendedor'),('supervisor','Supervisor')] %}<option value={{k}} {% if r.role==k %}selected{% endif %}>{{v}}</option>{% endfor %}</select><label>Nova senha (opcional, mínimo 12 caracteres)<input name=password type=password minlength=12 autocomplete=new-password></label><label><input type=checkbox name=active value=1 {% if r.active %}checked{% endif %}>Acesso ativo</label><button>Salvar funcionário</button></form></section>{% endfor %}''',u,rows=rows)
@app.route('/produtividade',methods=['GET','POST'])
def productivity():
 today=localday(); day=date.fromisoformat(request.values.get('day',str(today)))
 with db() as c:
  u=user(c); role=u['role']; actor=u['id'] if role=='seller' else request.values.get('actor',type=int)
  if request.method=='POST':
   if role=='supervisor' or not actor or day>today: abort(403)
   if not c.execute("SELECT id FROM users WHERE id=%s AND role='seller'",(actor,)).fetchone(): abort(400)
   sources={x:num('src'+str(i)) for i,x in enumerate(SOURCES)}; calls=num('calls'); answered=num('answered')
   if answered>calls: abort(400,'Ligações atendidas não podem superar realizadas.')
   c.execute('INSERT INTO daily_work VALUES(%s,%s,%s::jsonb,%s,%s,%s,%s) ON CONFLICT(actor,day) DO UPDATE SET sources=excluded.sources,calls=excluded.calls,answered=excluded.answered,ads=excluded.ads,appointments=excluded.appointments',(actor,day,json.dumps(sources),calls,answered,num('ads'),num('appointments')))
   return redirect('/produtividade?day='+str(day)+'&actor='+str(actor))
  start=date.fromisoformat(request.args.get('start',str(day.replace(day=1)))); end=date.fromisoformat(request.args.get('end',str(today)))
  people=c.execute("SELECT id,name,adgoal FROM users WHERE role='seller' AND (%s<>'seller' OR id=%s) ORDER BY name",(role,u['id'])).fetchall()
  if actor and actor not in [x['id'] for x in people]: abort(403)
  row=c.execute('SELECT * FROM daily_work WHERE actor=%s AND day=%s',(actor,day)).fetchone() if actor else None
  rows=c.execute('SELECT d.*,u.name,u.adgoal FROM daily_work d JOIN users u ON u.id=d.actor WHERE day BETWEEN %s AND %s AND (%s::integer IS NULL OR actor=%s) ORDER BY day DESC,u.name',(start,end,actor,actor)).fetchall() if role!='supervisor' or actor else []
  if role=='admin' and request.args.get('export')=='1':
   out=io.StringIO(); w=csv.writer(out,delimiter=';'); w.writerow(['Vendedor','Data',*SOURCES,'Recebidos','Realizadas','Atendidas','Não atendidas','Anúncios','Agendamentos']);
   for r in rows: w.writerow([r['name'],r['day'],*[r['sources'].get(x,0) for x in SOURCES],sum(r['sources'].values()),r['calls'],r['answered'],r['calls']-r['answered'],r['ads'],r['appointments']])
   return Response('\ufeff'+out.getvalue(),mimetype='text/csv',headers={'Content-Disposition':'attachment; filename=produtividade.csv'})
 return page('''<h2>Produtividade diária</h2><section><form method=get>{% if u.role!='seller' %}<select name=actor><option value="">{% if u.role=='admin' %}Todos{% else %}Selecione um vendedor{% endif %}</option>{% for p in people %}<option value={{p.id}} {% if p.id==actor %}selected{% endif %}>{{p.name}} · meta {{p.adgoal}} anúncios/dia</option>{% endfor %}</select>{% endif %}<label>Dia para lançamento<input type=date name=day value="{{day}}"></label><label>De<input type=date name=start value="{{start}}"></label><label>Até<input type=date name=end value="{{end}}"></label><button>Consultar</button>{% if u.role=='admin' %}<button name=export value=1>Exportar CSV / Excel</button>{% endif %}</form></section>{% if actor and u.role!='supervisor' %}<section><h2>Preencher / editar dia</h2><form method=post><input type=hidden name=csrf value="{{csrf}}"><input type=hidden name=actor value={{actor}}><input type=hidden name=day value="{{day}}">{% for x in sources %}<label>{{x}} — números recebidos<input type=number min=0 name=src{{loop.index0}} value="{{row.sources.get(x,0) if row else 0}}" required></label>{% endfor %}{% for k,v in [('calls','Ligações realizadas'),('answered','Ligações atendidas'),('ads','Anúncios publicados'),('appointments','Agendamentos')] %}<label>{{v}}<input type=number min=0 name={{k}} value="{{row[k] if row else 0}}" required></label>{% endfor %}<button>Salvar dia</button></form></section>{% endif %}<section><h2>Histórico por vendedor</h2>{% if u.role=='admin' %}<p>Dias registrados: {{rows|map(attribute='sources')|list|length}} dias/vendedor registrados · Ligações: {{rows|sum(attribute='calls')}} · Atendidas: {{rows|sum(attribute='answered')}} · Anúncios: {{rows|sum(attribute='ads')}} · Agendamentos: {{rows|sum(attribute='appointments')}}</p>{% endif %}<table><tr><th>Vendedor / dia</th><th>Fontes / recebidos</th><th>Realizadas</th><th>Atendidas</th><th>Não atendidas</th><th>Anúncios / meta</th><th>Agendamentos</th></tr>{% for r in rows %}<tr><td>{{r.name}}<br>{{r.day}}</td><td>{{r.sources.values()|sum}}{% for k,v in r.sources.items() if v %}<br>{{k}}: {{v}}{% endfor %}</td><td>{{r.calls}}</td><td>{{r.answered}}</td><td>{{r.calls-r.answered}}</td><td>{{r.ads}} / {{r.adgoal}}</td><td>{{r.appointments}}</td></tr>{% else %}<tr><td colspan=7>Nenhum lançamento para a seleção.</td></tr>{% endfor %}</table></section>''',u,actor=actor,people=people,row=row,rows=rows,day=day,start=start,end=end,sources=SOURCES)
@app.route('/supervisao',methods=['GET','POST'])
def supervision_panel():
 with db() as c:
  u=user(c); role=u['role']; uid=u['id']
  if role=='seller': abort(403)
  if request.method=='POST':
   f=request.form; cl=c.execute('SELECT * FROM clients WHERE id=%s',(f.get('client',type=int),)).fetchone()
   if not cl or not f['note'].strip() or f['status'] not in STAGES: abort(400)
   attended=datetime.fromisoformat(f['attended']); rid=f.get('id',type=int); values=(attended,f['channel'],f['status'],f['note'],f.get('next_return') or None)
   if rid:
    old=c.execute('SELECT * FROM supervision WHERE id=%s AND (%s=\'admin\' OR actor=%s) FOR UPDATE',(rid,role,uid)).fetchone()
    if not old or old['client']!=cl['id']: abort(403)
    c.execute('UPDATE supervision SET attended=%s,channel=%s,status=%s,note=%s,next_return=%s WHERE id=%s',values+(rid,))
   else: c.execute('INSERT INTO supervision(actor,client,owner,attended,channel,status,note,next_return) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)',(uid,cl['id'],cl['owner'])+values)
   c.execute('INSERT INTO events(client,actor,kind,note) VALUES(%s,%s,%s,%s)',(cl['id'],uid,'supervision_edit' if rid else 'supervision',str(attended)+' · '+f['status']+' · '+f['note']))
   return redirect('/supervisao')
  clients=c.execute('SELECT c.id,c.name,c.phone,u.name seller FROM clients c LEFT JOIN users u ON u.id=c.owner ORDER BY c.name').fetchall()
  start=request.args.get('start',str(localday().replace(day=1))); end=request.args.get('end',str(localday())); seller=request.args.get('seller',type=int); supervisor=request.args.get('supervisor',type=int)
  rows=c.execute("SELECT s.*,c.name client_name,c.phone,a.name supervisor,o.name seller FROM supervision s JOIN clients c ON c.id=s.client JOIN users a ON a.id=s.actor LEFT JOIN users o ON o.id=s.owner WHERE (%s='admin' OR s.actor=%s) AND attended::date BETWEEN %s AND %s AND (%s::integer IS NULL OR s.owner=%s) AND (%s::integer IS NULL OR s.actor=%s) ORDER BY attended DESC",(role,uid,start,end,seller,seller,supervisor,supervisor)).fetchall()
  edit=next((r for r in rows if r['id']==request.args.get('edit',type=int)),None); people=c.execute('SELECT id,name,role FROM users ORDER BY name').fetchall()
 return page('''<h2>{{'Relatórios de supervisão' if u.role=='admin' else 'Atendimentos e acompanhamentos'}}</h2><section><h2>{{'Editar atendimento' if edit else 'Registrar atendimento'}}</h2><form method=post><input type=hidden name=csrf value="{{csrf}}">{% if edit %}<input type=hidden name=id value={{edit.id}}><input type=hidden name=client value={{edit.client}}><p>{{edit.client_name}} · {{edit.seller}}</p>{% else %}<label>Cliente / vendedor<select name=client required>{% for c in clients %}<option value={{c.id}}>{{c.name}} · {{c.phone}} · {{c.seller}}</option>{% endfor %}</select></label>{% endif %}<label>Data e horário<input type=datetime-local name=attended required value="{{edit.attended.strftime('%Y-%m-%dT%H:%M') if edit else now}}"></label><label>Canal<select name=channel>{% for x in ['WhatsApp','Ligação','Presencial','Outros'] %}<option {% if edit and edit.channel==x %}selected{% endif %}>{{x}}</option>{% endfor %}</select></label><label>Situação<select name=status>{% for x in stages %}<option {% if edit and edit.status==x %}selected{% endif %}>{{x}}</option>{% endfor %}</select></label><label>Relatório<textarea name=note required>{{edit.note if edit else ''}}</textarea></label><label>Próximo retorno<input type=date name=next_return value="{{edit.next_return or '' if edit else ''}}"></label><button>Salvar atendimento</button></form></section><section><form method=get><input type=date name=start value="{{start}}"><input type=date name=end value="{{end}}"><select name=seller><option value="">Todos os vendedores</option>{% for p in people if p.role=='seller' %}<option value={{p.id}} {% if seller==p.id %}selected{% endif %}>{{p.name}}</option>{% endfor %}</select>{% if u.role=='admin' %}<select name=supervisor><option value="">Todos os supervisores</option>{% for p in people if p.role!='seller' %}<option value={{p.id}} {% if supervisor==p.id %}selected{% endif %}>{{p.name}}</option>{% endfor %}</select>{% endif %}<button>Filtrar</button></form><p>{{rows|length}} atendimentos no período</p>{% for r in rows %}<article><h3>{{r.client_name}} · {{r.attended}}</h3><p>Vendedor: {{r.seller}} · Supervisor: {{r.supervisor}} · {{r.channel}} · {{r.status}}</p><p>{{r.note}}</p><p>Retorno: {{r.next_return or 'Não definido'}}</p><a href="/supervisao?edit={{r.id}}&start={{start}}&end={{end}}">Editar atendimento</a></article>{% endfor %}</section>''',u,clients=clients,rows=rows,edit=edit,people=people,start=start,end=end,seller=seller,supervisor=supervisor,stages=STAGES,now=datetime.now(ZoneInfo('America/Sao_Paulo')).strftime('%Y-%m-%dT%H:%M'))

if __name__=='__main__': init();app.run(host='0.0.0.0',port=8000)
