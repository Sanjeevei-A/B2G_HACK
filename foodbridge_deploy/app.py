import os
import sqlite3
import json
import random
from datetime import datetime, timedelta
from flask import Flask, render_template, request, jsonify, redirect, url_for

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'foodbridge-secret-change-in-prod')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH  = os.environ.get('DB_PATH', os.path.join(BASE_DIR, 'foodbridge.db'))

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn

def init_db():
    conn = get_db(); c = conn.cursor()
    c.executescript('''
        CREATE TABLE IF NOT EXISTS donors (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            organization TEXT, contact TEXT NOT NULL, address TEXT NOT NULL,
            zone TEXT NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS ngos (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            contact TEXT NOT NULL, address TEXT NOT NULL, zone TEXT NOT NULL,
            capacity INTEGER NOT NULL, created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS surplus (
            id INTEGER PRIMARY KEY AUTOINCREMENT, donor_id INTEGER NOT NULL,
            food_type TEXT NOT NULL, category TEXT NOT NULL, quantity INTEGER NOT NULL,
            unit TEXT NOT NULL, expiry_time TEXT NOT NULL, pickup_ready TEXT NOT NULL,
            condition TEXT NOT NULL, safety_confirmed INTEGER DEFAULT 0,
            status TEXT DEFAULT "available", created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (donor_id) REFERENCES donors(id));
        CREATE TABLE IF NOT EXISTS demand (
            id INTEGER PRIMARY KEY AUTOINCREMENT, ngo_id INTEGER NOT NULL,
            meals_required INTEGER NOT NULL, urgency TEXT NOT NULL,
            distribution_window_start TEXT NOT NULL, distribution_window_end TEXT NOT NULL,
            notes TEXT, status TEXT DEFAULT "open",
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (ngo_id) REFERENCES ngos(id));
        CREATE TABLE IF NOT EXISTS matches (
            id INTEGER PRIMARY KEY AUTOINCREMENT, surplus_id INTEGER NOT NULL,
            demand_id INTEGER NOT NULL, meals_matched INTEGER NOT NULL,
            match_score REAL NOT NULL, status TEXT DEFAULT "pending",
            pickup_confirmed_at TIMESTAMP, delivery_confirmed_at TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (surplus_id) REFERENCES surplus(id),
            FOREIGN KEY (demand_id) REFERENCES demand(id));
        CREATE TABLE IF NOT EXISTS safety_checks (
            id INTEGER PRIMARY KEY AUTOINCREMENT, surplus_id INTEGER NOT NULL,
            checker TEXT NOT NULL, expiry_valid INTEGER, condition_ok INTEGER,
            temperature_ok INTEGER, packaging_ok INTEGER, notes TEXT, passed INTEGER,
            checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (surplus_id) REFERENCES surplus(id));
        CREATE TABLE IF NOT EXISTS activity_log (
            id INTEGER PRIMARY KEY AUTOINCREMENT, event_type TEXT NOT NULL,
            description TEXT NOT NULL, entity_id INTEGER, entity_type TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP);
    ''')
    conn.commit()
    c.execute("SELECT COUNT(*) FROM donors")
    if c.fetchone()[0] == 0:
        seed_data(c); conn.commit()
    conn.close()

def seed_data(c):
    now = datetime.now()
    for row in [('Rahul Sharma','Grand Feast Hotel','9876543210','12 MG Road, Chennai','Central'),
                ('Priya Nair','FreshMart Supermarket','9876543211','45 Anna Nagar, Chennai','North'),
                ('Amit Kumar','Spice Garden Restaurant','9876543212','78 T Nagar, Chennai','South'),
                ('Sunita Reddy','Tasty Bites Catering','9876543213','23 Velachery, Chennai','East'),
                ('Rajesh Menon','City Bakery','9876543214','56 Adyar, Chennai','South')]:
        c.execute("INSERT INTO donors (name,organization,contact,address,zone) VALUES (?,?,?,?,?)", row)
    for row in [('Feeding India Foundation','9123456789','34 Egmore, Chennai','Central',500),
                ('Hope Kitchen','9123456790','12 Perambur, Chennai','North',300),
                ('Meal4All NGO','9123456791','67 Tambaram, Chennai','South',400),
                ('Urban Food Relief','9123456792','89 Sholinganallur, Chennai','East',250),
                ('Nourish Chennai','9123456793','45 Porur, Chennai','West',350)]:
        c.execute("INSERT INTO ngos (name,contact,address,zone,capacity) VALUES (?,?,?,?,?)", row)
    foods=[('Cooked Rice','Cooked Food'),('Dal Tadka','Cooked Food'),('Vegetable Curry','Cooked Food'),
           ('Bread Loaves','Bakery'),('Fresh Fruits','Raw Produce'),('Packaged Meals','Packaged')]
    for i in range(1,6):
        ft,cat=random.choice(foods)
        exp=now+timedelta(hours=random.randint(4,48)); pu=now+timedelta(hours=random.randint(0,3))
        c.execute("INSERT INTO surplus (donor_id,food_type,category,quantity,unit,expiry_time,pickup_ready,condition,safety_confirmed,status) VALUES (?,?,?,?,?,?,?,?,1,'available')",
                  (i,ft,cat,random.randint(50,500),'kg',exp.strftime('%Y-%m-%dT%H:%M'),pu.strftime('%Y-%m-%dT%H:%M'),random.choice(['Excellent','Good','Acceptable'])))
    for i in range(1,6):
        ws=now+timedelta(hours=random.randint(1,6)); we=ws+timedelta(hours=4)
        c.execute("INSERT INTO demand (ngo_id,meals_required,urgency,distribution_window_start,distribution_window_end,status) VALUES (?,?,?,?,?,'open')",
                  (i,random.randint(100,400),random.choice(['critical','high','medium','low']),ws.strftime('%Y-%m-%dT%H:%M'),we.strftime('%Y-%m-%dT%H:%M')))
    c.execute("INSERT INTO matches (surplus_id,demand_id,meals_matched,match_score,status,pickup_confirmed_at,delivery_confirmed_at) VALUES (1,1,200,0.92,'delivered',datetime('now','-2 hours'),datetime('now','-1 hour'))")
    c.execute("INSERT INTO matches (surplus_id,demand_id,meals_matched,match_score,status,pickup_confirmed_at) VALUES (2,2,150,0.85,'in_transit',datetime('now','-30 minutes'))")
    c.execute("UPDATE surplus SET status='matched' WHERE id IN (1,2)")
    c.execute("UPDATE demand  SET status='matched' WHERE id IN (1,2)")
    c.execute("INSERT INTO activity_log (event_type,description) VALUES ('delivery','200 meals delivered — Grand Feast Hotel → Feeding India Foundation'),('match','150 meals in transit — FreshMart → Hope Kitchen'),('surplus','New surplus: 300 kg Cooked Rice posted by Spice Garden'),('demand','Urgent demand logged by Urban Food Relief (critical)')")

@app.route('/')
def dashboard():
    conn=get_db(); c=conn.cursor()
    c.execute("SELECT COUNT(*) FROM surplus WHERE status='available'"); available_surplus=c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(quantity),0) FROM surplus WHERE status='available'"); total_food_kg=c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM demand WHERE status='open'"); open_demands=c.fetchone()[0]
    c.execute("SELECT COALESCE(SUM(meals_matched),0) FROM matches WHERE status='delivered'"); meals_delivered=c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM matches WHERE status='delivered'"); completed_matches=c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM matches WHERE status='in_transit'"); active_deliveries=c.fetchone()[0]
    c.execute("SELECT AVG((julianday(delivery_confirmed_at)-julianday(created_at))*24*60) FROM matches WHERE delivery_confirmed_at IS NOT NULL"); avg_response=c.fetchone()[0] or 0
    c.execute("SELECT m.*,s.food_type,s.quantity,s.unit,d2.name as donor_name,n.name as ngo_name FROM matches m JOIN surplus s ON m.surplus_id=s.id JOIN donors d2 ON s.donor_id=d2.id JOIN demand dm ON m.demand_id=dm.id JOIN ngos n ON dm.ngo_id=n.id ORDER BY m.created_at DESC LIMIT 6"); recent_matches=c.fetchall()
    c.execute("SELECT * FROM activity_log ORDER BY created_at DESC LIMIT 8"); activity=c.fetchall()
    c.execute("SELECT d.zone,COUNT(*) as cnt FROM surplus s JOIN donors d ON s.donor_id=d.id WHERE s.status='available' GROUP BY d.zone"); zone_data=c.fetchall()
    c.execute("SELECT urgency,COUNT(*) as cnt FROM demand WHERE status='open' GROUP BY urgency"); urgency_data=c.fetchall()
    conn.close()
    return render_template('dashboard.html',available_surplus=available_surplus,total_food_kg=total_food_kg,open_demands=open_demands,meals_delivered=meals_delivered,completed_matches=completed_matches,active_deliveries=active_deliveries,avg_response=round(avg_response,1),recent_matches=recent_matches,activity=activity,zone_data=json.dumps([dict(r) for r in zone_data]),urgency_data=json.dumps([dict(r) for r in urgency_data]))

@app.route('/surplus', methods=['GET','POST'])
def surplus():
    conn=get_db(); c=conn.cursor()
    if request.method=='POST':
        data=request.form; errors=[]
        if not data.get('donor_id'): errors.append('Donor is required')
        if not data.get('food_type'): errors.append('Food type is required')
        if not data.get('quantity') or int(data.get('quantity',0))<=0: errors.append('Valid quantity required')
        if not data.get('expiry_time'): errors.append('Expiry time is required')
        if not data.get('pickup_ready'): errors.append('Pickup ready time is required')
        if not data.get('condition'): errors.append('Food condition is required')
        if data.get('safety_confirmed')!='on': errors.append('Safety confirmation is mandatory')
        if not errors:
            c.execute("INSERT INTO surplus (donor_id,food_type,category,quantity,unit,expiry_time,pickup_ready,condition,safety_confirmed) VALUES (?,?,?,?,?,?,?,?,1)",
                      (data['donor_id'],data['food_type'],data.get('category','Other'),data['quantity'],data.get('unit','kg'),data['expiry_time'],data['pickup_ready'],data['condition']))
            sid=c.lastrowid
            c.execute("INSERT INTO activity_log (event_type,description,entity_id,entity_type) VALUES (?,?,?,?)",('surplus',f"New surplus: {data['quantity']} {data.get('unit','kg')} {data['food_type']}",sid,'surplus'))
            conn.commit(); conn.close(); return redirect(url_for('surplus',success=1))
        c.execute("SELECT * FROM donors ORDER BY name"); donors=c.fetchall()
        conn.close(); return render_template('surplus.html',donors=donors,errors=errors,form=data)
    c.execute("SELECT s.*,d.name as donor_name,d.zone,d.organization FROM surplus s JOIN donors d ON s.donor_id=d.id ORDER BY s.created_at DESC"); surplus_list=c.fetchall()
    c.execute("SELECT * FROM donors ORDER BY name"); donors=c.fetchall()
    conn.close(); return render_template('surplus.html',surplus_list=surplus_list,donors=donors,success=request.args.get('success'))

@app.route('/demand', methods=['GET','POST'])
def demand():
    conn=get_db(); c=conn.cursor()
    if request.method=='POST':
        data=request.form; errors=[]
        if not data.get('ngo_id'): errors.append('NGO is required')
        if not data.get('meals_required') or int(data.get('meals_required',0))<=0: errors.append('Valid meal count required')
        if not data.get('urgency'): errors.append('Urgency level is required')
        if not data.get('distribution_window_start'): errors.append('Distribution start time required')
        if not data.get('distribution_window_end'): errors.append('Distribution end time required')
        if not errors:
            c.execute("INSERT INTO demand (ngo_id,meals_required,urgency,distribution_window_start,distribution_window_end,notes) VALUES (?,?,?,?,?,?)",
                      (data['ngo_id'],data['meals_required'],data['urgency'],data['distribution_window_start'],data['distribution_window_end'],data.get('notes','')))
            did=c.lastrowid
            c.execute("INSERT INTO activity_log (event_type,description,entity_id,entity_type) VALUES (?,?,?,?)",('demand',f"New demand: {data['meals_required']} meals ({data['urgency']} urgency)",did,'demand'))
            conn.commit(); conn.close(); return redirect(url_for('demand',success=1))
        c.execute("SELECT * FROM ngos ORDER BY name"); ngos=c.fetchall()
        conn.close(); return render_template('demand.html',ngos=ngos,errors=errors,form=data)
    c.execute("SELECT d.*,n.name as ngo_name,n.zone,n.address FROM demand d JOIN ngos n ON d.ngo_id=n.id ORDER BY CASE d.urgency WHEN 'critical' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 ELSE 4 END,d.created_at DESC"); demand_list=c.fetchall()
    c.execute("SELECT * FROM ngos ORDER BY name"); ngos=c.fetchall()
    conn.close(); return render_template('demand.html',demand_list=demand_list,ngos=ngos,success=request.args.get('success'))

@app.route('/matching', methods=['GET','POST'])
def matching():
    conn=get_db(); c=conn.cursor()
    if request.method=='POST':
        c.execute("SELECT s.*,d.zone as donor_zone,d.name as donor_name FROM surplus s JOIN donors d ON s.donor_id=d.id WHERE s.status='available' AND s.safety_confirmed=1 AND s.expiry_time>datetime('now') ORDER BY s.expiry_time ASC"); avail=c.fetchall()
        c.execute("SELECT dm.*,n.zone as ngo_zone,n.name as ngo_name FROM demand dm JOIN ngos n ON dm.ngo_id=n.id WHERE dm.status='open' ORDER BY CASE dm.urgency WHEN 'critical' THEN 1 WHEN 'high' THEN 2 WHEN 'medium' THEN 3 ELSE 4 END"); opens=c.fetchall()
        for s in avail:
            for d in opens:
                c.execute("SELECT id FROM matches WHERE surplus_id=? AND demand_id=?",(s['id'],d['id']))
                if c.fetchone(): continue
                score=0.5+(0.3 if s['donor_zone']==d['ngo_zone'] else 0)+{'critical':0.2,'high':0.15,'medium':0.1,'low':0.05}.get(d['urgency'],0)
                try:
                    h=(datetime.strptime(s['expiry_time'],'%Y-%m-%dT%H:%M')-datetime.now()).total_seconds()/3600
                    score+=(0.15 if h<6 else 0.1 if h<12 else 0)
                except: pass
                score=min(round(score,2),1.0); meals=min(s['quantity']*2,d['meals_required'])
                c.execute("INSERT INTO matches (surplus_id,demand_id,meals_matched,match_score) VALUES (?,?,?,?)",(s['id'],d['id'],meals,score))
                c.execute("UPDATE surplus SET status='matched' WHERE id=?",(s['id'],))
                c.execute("UPDATE demand SET status='matched' WHERE id=?",(d['id'],))
                c.execute("INSERT INTO activity_log (event_type,description) VALUES (?,?)",('match',f"Match: {meals} meals — {s['donor_name']} → {d['ngo_name']} (score {score})"))
                break
        conn.commit()
    c.execute("SELECT m.*,s.food_type,s.quantity,s.unit,s.expiry_time,d2.name as donor_name,d2.zone as donor_zone,dm.meals_required,dm.urgency,n.name as ngo_name,n.zone as ngo_zone FROM matches m JOIN surplus s ON m.surplus_id=s.id JOIN donors d2 ON s.donor_id=d2.id JOIN demand dm ON m.demand_id=dm.id JOIN ngos n ON dm.ngo_id=n.id ORDER BY m.created_at DESC"); matches=c.fetchall()
    c.execute("SELECT COUNT(*) FROM surplus WHERE status='available' AND safety_confirmed=1"); ready_surplus=c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM demand WHERE status='open'"); open_dem=c.fetchone()[0]
    conn.close(); return render_template('matching.html',matches=matches,ready_surplus=ready_surplus,open_demands=open_dem,triggered=request.method=='POST')

@app.route('/api/confirm/<int:match_id>/<action>', methods=['POST'])
def confirm_action(match_id,action):
    conn=get_db(); c=conn.cursor(); now=datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if action=='pickup':
        c.execute("UPDATE matches SET pickup_confirmed_at=?,status='in_transit' WHERE id=?",(now,match_id))
        c.execute("INSERT INTO activity_log (event_type,description) VALUES (?,?)",('pickup',f'Pickup confirmed for match #{match_id}'))
    elif action=='delivery':
        c.execute("UPDATE matches SET delivery_confirmed_at=?,status='delivered' WHERE id=?",(now,match_id))
        c.execute("INSERT INTO activity_log (event_type,description) VALUES (?,?)",('delivery',f'Delivery confirmed for match #{match_id}'))
    conn.commit(); conn.close(); return jsonify({'success':True})

@app.route('/safety', methods=['GET','POST'])
def safety():
    conn=get_db(); c=conn.cursor()
    if request.method=='POST':
        data=request.form
        ev=1 if data.get('expiry_valid') else 0; cv=1 if data.get('condition_ok') else 0
        tv=1 if data.get('temperature_ok') else 0; pv=1 if data.get('packaging_ok') else 0
        passed=1 if (ev and cv and tv and pv) else 0
        c.execute("INSERT INTO safety_checks (surplus_id,checker,expiry_valid,condition_ok,temperature_ok,packaging_ok,notes,passed) VALUES (?,?,?,?,?,?,?,?)",
                  (data['surplus_id'],data['checker'],ev,cv,tv,pv,data.get('notes',''),passed))
        if passed: c.execute("UPDATE surplus SET safety_confirmed=1 WHERE id=?",(data['surplus_id'],))
        conn.commit(); conn.close(); return redirect(url_for('safety',success=1))
    c.execute("SELECT s.*,d.name as donor_name,d.organization FROM surplus s JOIN donors d ON s.donor_id=d.id WHERE s.status IN ('available','matched') ORDER BY s.expiry_time ASC"); surplus_list=c.fetchall()
    c.execute("SELECT sc.*,s.food_type,s.quantity,s.unit,d.name as donor_name FROM safety_checks sc JOIN surplus s ON sc.surplus_id=s.id JOIN donors d ON s.donor_id=d.id ORDER BY sc.checked_at DESC LIMIT 10"); checks=c.fetchall()
    conn.close(); return render_template('safety.html',surplus_list=surplus_list,checks=checks,success=request.args.get('success'))

@app.route('/donors', methods=['GET','POST'])
def donors():
    conn=get_db(); c=conn.cursor()
    if request.method=='POST':
        data=request.form
        c.execute("INSERT INTO donors (name,organization,contact,address,zone) VALUES (?,?,?,?,?)",(data['name'],data.get('organization',''),data['contact'],data['address'],data['zone']))
        conn.commit(); conn.close(); return redirect(url_for('donors',success=1))
    c.execute("SELECT d.*,COUNT(s.id) as total_surplus,COALESCE(SUM(s.quantity),0) as total_kg FROM donors d LEFT JOIN surplus s ON d.id=s.donor_id GROUP BY d.id ORDER BY d.name"); donors_list=c.fetchall()
    conn.close(); return render_template('donors.html',donors_list=donors_list,success=request.args.get('success'))

@app.route('/ngos', methods=['GET','POST'])
def ngos():
    conn=get_db(); c=conn.cursor()
    if request.method=='POST':
        data=request.form
        c.execute("INSERT INTO ngos (name,contact,address,zone,capacity) VALUES (?,?,?,?,?)",(data['name'],data['contact'],data['address'],data['zone'],data['capacity']))
        conn.commit(); conn.close(); return redirect(url_for('ngos',success=1))
    c.execute("SELECT n.*,COUNT(d.id) as total_requests,COALESCE(SUM(d.meals_required),0) as total_meals FROM ngos n LEFT JOIN demand d ON n.id=d.ngo_id GROUP BY n.id ORDER BY n.name"); ngos_list=c.fetchall()
    conn.close(); return render_template('ngos.html',ngos_list=ngos_list,success=request.args.get('success'))

@app.route('/api/stats')
def api_stats():
    conn=get_db(); c=conn.cursor()
    c.execute("SELECT COALESCE(SUM(meals_matched),0) FROM matches WHERE status='delivered'"); meals=c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM matches WHERE status='delivered'"); deliveries=c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM surplus WHERE status='available'"); surplus=c.fetchone()[0]
    c.execute("SELECT COUNT(*) FROM demand WHERE status='open'"); demand=c.fetchone()[0]
    conn.close(); return jsonify({'meals':meals,'deliveries':deliveries,'surplus':surplus,'demand':demand})

init_db()

if __name__=='__main__':
    port=int(os.environ.get('PORT',5000))
    app.run(host='0.0.0.0',port=port,debug=os.environ.get('FLASK_ENV')=='development')
