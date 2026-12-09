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
  c.execute(SCHEMA); c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo bytea"); c.execute("ALTER TABLE users ADD COLUMN IF NOT EXISTS photo_type text"); c.execute("INSERT INTO users(name,email,password,role) VALUES (%s,%s,%s,'admin') ON CONFLICT(email) DO NOTHING",('Administrador',os.environ['ADMIN_EMAIL'].lower(),generate_password_hash(os.environ['ADMIN_PASSWORD'])))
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
HTML='''<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MULTICRED | Gestão comercial</title><style>
*{box-sizing:border-box}body{margin:0;background:#f1f4f9;color:#192b43;font:15px system-ui,sans-serif}aside{position:fixed;inset:0 auto 0 0;width:245px;background:#101d31;color:#fff;padding:28px 20px;overflow:auto} .brand{font-size:24px;font-weight:850;letter-spacing:1px;color:#e2bf69}.eyebrow{font-size:10px;letter-spacing:2px;text-transform:uppercase;color:#aab8cc}nav{display:grid;gap:7px;margin:36px 0}nav a{padding:12px;border-radius:8px;color:#dbe4f0;text-decoration:none}nav a.active,nav a:hover{background:#263b55;color:#f5d88c}main{margin-left:245px;padding:30px;max-width:1700px}header{display:flex;justify-content:space-between;align-items:center;gap:12px;margin-bottom:24px}h1{font-size:27px;margin:0}h2{font-size:20px;margin:0 0 18px}h3{font-size:15px}section{background:white;border:1px solid #e1e7ef;border-radius:15px;padding:22px;margin-bottom:20px;overflow:auto;box-shadow:0 4px 18px #15243a08}input,select,button{font:inherit;padding:10px 12px;border:1px solid #cbd5e1;border-radius:8px;max-width:100%;margin:4px}input,select{background:#f8fafc;color:#192b43}button{background:#142942;color:white;border:0;font-weight:650;cursor:pointer}button:hover{background:#36516e}a{color:#245c83}table{border-collapse:collapse;width:100%;white-space:nowrap}td,th{text-align:left;padding:13px;border-bottom:1px solid #e5eaf0}th{font-size:12px;color:#65758a;background:#f5f7fa}form{display:inline}small{color:#65758a}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(155px,1fr));gap:14px;margin-bottom:22px}.metric{background:#fff;border:1px solid #e1e7ef;border-top:4px solid #c9a34f;padding:20px;border-radius:12px}.metric b{display:block;font-size:24px;margin-top:9px;overflow-wrap:anywhere}.metric span{color:#65758a;font-size:12px}.board{display:flex;gap:14px;overflow:auto;padding-bottom:12px}.lane{flex:0 0 310px;background:#edf1f6;border-radius:12px;padding:12px}.lane h3{margin:4px 0 14px}.client{background:white;padding:13px;border-radius:10px;margin-bottom:10px;border:1px solid #dce4ee}.client form{display:flex;flex-wrap:wrap}.client input,.client select{min-width:0;width:100%;margin:4px 0}.client p{line-height:1.6}.client button{font-size:12px}.rank{display:flex;align-items:center;gap:12px;padding:12px 0;border-bottom:1px solid #e5eaf0}.rank strong{color:#a27b26}.bar{height:9px;background:#e7edf4;border-radius:8px;overflow:hidden;margin:7px 0 14px}.bar i{display:block;height:100%;background:#c9a34f}.login{min-height:100vh;display:grid;place-items:center;background:#101d31;padding:20px}.login main{margin:0;width:min(440px,100%);padding:0}.login section{padding:32px}.login input,.login button{display:block;width:100%;margin:12px 0}.login .brand{margin-bottom:25px}.profile{font-size:13px;color:#65758a}.logout{background:#263b55;width:100%;margin:0}.view[hidden],.client[hidden]{display:none!important}@media(max-width:760px){aside{position:static;width:100%;padding:16px}nav{display:flex;overflow:auto;margin:16px 0;white-space:nowrap}nav a{padding:9px}main{margin:0;padding:16px}header{align-items:flex-start}section{padding:15px}.logout{width:auto}.metric b{font-size:20px}}
.ranking-board{background:#101d31;color:#fff;padding:25px;border-radius:16px}.ranking-board h2,.ranking-board strong{color:#e2bf69}.ranking-board small{color:#c4d0df}.podium{display:flex;align-items:flex-end;justify-content:center;gap:12px;margin:24px 0}.podium-item{flex:1;text-align:center;min-width:0;overflow-wrap:anywhere}.avatar{width:72px;height:72px;border-radius:50%;object-fit:cover;border:3px solid #e2bf69;background:#263b55}.avatar-wrap{position:relative;display:inline-grid;place-items:center;width:72px;height:72px;border-radius:50%;background:#263b55;color:#e2bf69;font-size:28px}.avatar-wrap img{position:absolute;inset:0}.podium-base{margin-top:10px;border-radius:8px 8px 0 0;color:#101d31;font-size:26px;font-weight:bold;display:grid;place-items:center}.ranking-board .rank{border-color:#35465e;flex-wrap:wrap}.ranking-board .bar{background:#35465e;margin:6px 0}.ranking-board .rank-info{flex:1;min-width:120px}.ranking-board .rank .avatar-wrap,.ranking-board .rank .avatar{width:46px;height:46px}.ranking-board input{max-width:210px}.ranking-board button{background:#e2bf69;color:#101d31}.ranking-board .rank-value{text-align:right}.ranking-board .total{padding-top:20px}.ranking-board .total b{font-size:26px;color:#e2bf69}</style><body class="{{ 'login' if not u else '' }}">{% if u %}<aside><div class="brand">MULTICRED</div><div class="eyebrow">Gestão comercial</div><nav><a href="/#painel" data-nav="painel">▦ &nbsp; Painel</a><a href="/#clientes" data-nav="clientes">＋ &nbsp; Clientes e leads</a><a href="/#funil" data-nav="funil">▤ &nbsp; Funil de vendas</a><a href="/#anuncios" data-nav="anuncios">◈ &nbsp; Anúncios</a><a href="/#ligacoes" data-nav="ligacoes">☎ &nbsp; Ligações</a><a href="/#agenda" data-nav="agenda">□ &nbsp; Agenda</a>{% if u.role=='admin' %}<a href="/#ranking" data-nav="ranking">★ &nbsp; Ranking</a><a href="/#equipe" data-nav="equipe">◎ &nbsp; Equipe e metas</a>{% endif %}<a href="/alertas">◷ &nbsp; Alertas</a>{% if u.role=='admin' %}<a href="/inteligencia">▥ &nbsp; Inteligência gerencial</a>{% endif %}</nav><form method=post action=/logout><input type=hidden name=csrf value="{{csrf}}"><button class=logout>Sair</button></form></aside>{% endif %}<main>{% if u %}<header><div><div class=eyebrow style="color:#65758a">MULTICRED / Workspace</div><h1 id=heading>Gestão comercial</h1></div><div class=profile>{{u.name}} · {{ {'admin':'Administrador','seller':'Vendedor','supervisor':'Supervisor'}[u.role] }}</div></header>{% else %}<div class=brand>MULTICRED</div>{% endif %}{{body|safe}}</main><script>function show(){let views=[...document.querySelectorAll('.view')];if(!views.length)return;let id=location.hash.slice(1)||sessionStorage.getItem('mcview')||'painel';if(!views.some(v=>v.id===id))id='painel';views.forEach(v=>v.hidden=v.id!==id);document.querySelectorAll('[data-nav]').forEach(a=>a.classList.toggle('active',a.dataset.nav===id));sessionStorage.setItem('mcview',id);document.getElementById('heading').textContent=views.find(v=>v.id===id).dataset.title}window.addEventListener('hashchange',show);show();setInterval(()=>{let r=document.getElementById("ranking");if(r&&!r.hidden&&!document.hidden&&!Array.from(r.querySelectorAll("input[type=file]")).some(x=>x.files.length)&&!r.contains(document.activeElement))location.reload()},30000);</script></body></html>'''
def page(body,u=None,**kw): return render_template_string(HTML,u=u,csrf=session['csrf'],body=render_template_string(body,u=u,csrf=session['csrf'],**kw))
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
  rows=c.execute('SELECT events.*,users.name FROM events JOIN users ON actor=users.id WHERE client=%s ORDER BY created DESC',(id,)).fetchall()
 return page('<h2>{{cl.name}}</h2>{% for r in rows %}<section>{{r.created}} · {{r.name}} · {{r.kind}} · {{r.note or ""}}</section>{% endfor %}',u,cl=cl,rows=rows)
DASH='''{% macro hidden(a) %}<input type=hidden name=csrf value="{{csrf}}"><input type=hidden name=action value="{{a}}">{% endmacro %}{% macro owners() %}<select name=owner>{% for s in sellers %}<option value={{s.id}} {% if s.id==u.id %}selected{% endif %}>{{s.name}}</option>{% endfor %}</select>{% endmacro %}
<div class=view id=painel data-title="Painel de produtividade"><div class=cards>{% for label,field in [('Leads recebidos','leads'),('Atendimentos','att'),('Anúncios','ads'),('Ligações','calls'),('Vendas concluídas','sales'),('Crédito (R$)','volume')] %}<div class=metric><span>{{label}}</span><b>{{stats|sum(attribute=field)}}</b></div>{% endfor %}</div><section><h2>Produtividade</h2><form method=get><select name=period>{% for k,v in [('day','Hoje'),('week','Últimos 7 dias'),('month','Mês'),('year','Ano')] %}<option value={{k}} {% if period==k %}selected{% endif %}>{{v}}</option>{% endfor %}</select><button>Filtrar</button></form><table><tr>{% for h in ['Usuário','Perfil','Leads','Atendimentos','Anúncios','Ligações','Cadastros','Fechamentos','Crédito (R$)','Meta (R$)'] %}<th>{{h}}</th>{% endfor %}</tr>{% for s in stats %}<tr><td>{{s.name}}</td><td>{{ {'admin':'Administrador','supervisor':'Supervisor','seller':'Vendedor'}[s.role] }}</td><td>{{s.leads}}</td><td>{{s.att}}</td><td>{{s.ads}}</td><td>{{s.calls}}</td><td>{{s.cad}}</td><td>{{s.sales}}</td><td>{{s.volume}}</td><td>{{s.goal}}</td></tr>{% endfor %}</table></section><section><h2>Crédito por usuário</h2>{% set total=stats|sum(attribute="volume") %}{% for s in stats %}<small>{{s.name}} · R$ {{s.volume}}</small><div class=bar><i style="width:{{ (100*s.volume/total) if total else 0 }}%"></i></div>{% endfor %}</section></div>
{% if u.role=='admin' %}<div class=view id=ranking data-title=Ranking><section class="ranking-board"><h2>MULTICRED · Ranking comercial</h2><small>Exclusivo do administrador · Atualizado ao carregar a página</small><form method=get action="/#ranking"><select name=period>{% for k,v in [('day','Hoje'),('week','Últimos 7 dias'),('month','Mês'),('year','Ano')] %}<option value={{k}} {% if period==k %}selected{% endif %}>{{v}}</option>{% endfor %}</select><select name=order><option value=volume {% if order=='volume' %}selected{% endif %}>Volume de crédito</option><option value=sales {% if order=='sales' %}selected{% endif %}>Quantidade de vendas</option></select><button>Filtrar / atualizar</button></form>{% macro avatar(s) %}<span class=avatar-wrap>{{s.name[:1]|upper}}<img class=avatar src="/ranking/photo/{{s.id}}" alt="" onerror="this.remove()"></span>{% endmacro %}{% macro money(v) %}R$ {{ ('{:,.2f}'.format(v)).replace(',','@').replace('.',',').replace('@','.') }}{% endmacro %}<div class=podium>{% for i in [1,0,2] if i < ranking|length %}{% set s=ranking[i] %}<div class=podium-item><h3>{{'🏆' if i==0 else ('2º' if i==1 else '3º')}}</h3>{{avatar(s)}}<p><b>{{s.name}}</b></p><strong>{{money(s.volume)}}</strong><p>{{s.sales}} vendas</p><div class=podium-base style="height:{{[105,75,50][i]}}px;background:{{['#e2bf69','#bfc9d5','#bc875a'][i]}}">{{i+1}}º</div></div>{% endfor %}</div>{% set peak=ranking[0][order] if ranking else 0 %}{% for s in ranking %}<div class=rank><strong>{{loop.index}}º</strong>{{avatar(s)}}<div class=rank-info><b>{{s.name}}</b><div class=bar><i style="width:{{100*s[order]/peak if peak else 0}}%"></i></div><small>{{s.sales}} vendas · {% if period=='month' and s.goal and s.goal>0 %}{{'%.1f'|format(100*s.volume/s.goal)}}% da meta mensal{% else %}Meta mensal: {{money(s.goal or 0)}}{% endif %}</small></div><strong class=rank-value>{{money(s.volume)}}</strong><form method=post action=/action enctype=multipart/form-data>{{hidden('photo')}}<input type=hidden name=owner value={{s.id}}><input type=file name=photo accept="image/jpeg,image/png,image/webp" required aria-label="Foto de {{s.name}}"><button>Salvar foto</button></form></div>{% else %}<p>Nenhum vendedor cadastrado.</p>{% endfor %}<div class=total><small>VOLUME TOTAL DE CRÉDITO DOS VENDEDORES</small><br><b>{{money(ranking|sum(attribute='volume'))}}</b><p>{{ranking|sum(attribute='sales')}} vendas concluídas</p></div></section></div><div class=view id=equipe data-title="Equipe e metas"><section><h2>Criar usuário</h2><form method=post action=/action>{{hidden('user')}}<input name=name placeholder=Nome required><input name=email type=email required placeholder=Email><input name=password type=password minlength=12 required placeholder="Senha inicial"><select name=role><option value=seller>Vendedor</option><option value=supervisor>Supervisor</option></select><button>Criar</button></form><h2>Metas</h2><form method=post action=/action>{{hidden('goal')}}{{owners()}}<input name=goal type=number min=0 required placeholder="Meta mensal em R$"><input name=adgoal type=number min=0 required placeholder="Anúncios por dia"><button>Salvar</button></form></section></div>{% endif %}
<div class=view id=clientes data-title="Clientes e leads"><section><h2>Novo cliente / lead</h2><form method=post action=/action>{{hidden('client')}}<input name=name required placeholder=Nome><input name=phone required placeholder=WhatsApp><select name=product><option>Consórcio imóvel</option><option>Consórcio automóvel</option><option>Outros</option></select><input name=source placeholder=Origem>{{owners()}}<button>Cadastrar</button></form>{% if u.role!='seller' %}<h3>Importar Excel salvo como CSV</h3><form method=post action=/action enctype=multipart/form-data>{{hidden('import')}}{{owners()}}<input type=file name=file accept=.csv required><button>Importar</button></form>{% endif %}</section></div>
<div class=view id=funil data-title="Funil de vendas"><section><h2>Carteira e funil</h2><input id=search placeholder="Pesquisar cliente" oninput="document.querySelectorAll('.client').forEach(x=>x.hidden=!x.textContent.toLowerCase().includes(this.value.toLowerCase()))"><div class=board>{% for stage in stages %}<div class=lane><h3>{{stage}} · {{clients|selectattr("stage","equalto",stage)|list|length}}</h3>{% for cl in clients if cl.stage==stage %}<article class=client><p><b>{{cl.name}}</b> · {{cl.seller}} · {{cl.product}} · {{cl.source}} · <a href="https://wa.me/{{cl.phone}}" target=_blank rel=noopener>WhatsApp</a> · <a href="/history/{{cl.id}}">Histórico</a></p><form method=post action=/action>{{hidden('stage')}}<input type=hidden name=client value={{cl.id}}><select name=stage>{% for s in stages %}<option {% if s==cl.stage %}selected{% endif %}>{{s}}</option>{% endfor %}</select><input name=value type=number min=0 step=.01 value={{cl.value}}><button>Atualizar</button></form><form method=post action=/action>{{hidden('attendance')}}<input type=hidden name=client value={{cl.id}}><input name=note required placeholder="Resumo do atendimento"><button>Registrar atendimento</button></form>{% if u.role!='seller' %}<form method=post action=/action>{{hidden('transfer')}}<input type=hidden name=client value={{cl.id}}>{{owners()}}<button>Transferir lead</button></form>{% endif %}</article>{% endfor %}</div>{% endfor %}</div></section></div>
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

if __name__=='__main__': init();app.run(host='0.0.0.0',port=8000)
