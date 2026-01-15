from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.secret_key = "super_gizli_anahtar_pro"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# --- VERİTABANI MODELLERİ ---
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password = db.Column(db.String(50), nullable=False)
    tcoin = db.Column(db.Integer, default=500)

class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    desc = db.Column(db.String(200), nullable=False)
    price = db.Column(db.Integer, nullable=False)
    seller = db.Column(db.String(50), nullable=False)
    category = db.Column(db.String(50), default="Diğer")
    image_url = db.Column(db.String(500), default="https://via.placeholder.com/300x150")
    stock = db.Column(db.Integer, default=1)
    badge = db.Column(db.String(20), default="YENİ")

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    sender = db.Column(db.String(50), nullable=False)
    receiver = db.Column(db.String(50), nullable=False)
    content = db.Column(db.Text, nullable=False)
    timestamp = db.Column(db.DateTime, default=datetime.now)

# --- VERİTABANI OLUŞTURMA ---
def create_dummy_data():
    if not Product.query.first():
        products = [
            Product(title="Asil Vandal - Gold", desc="Full skinli hesap.", price=250, seller="Admin", category="Valorant", image_url="https://images.contentstack.io/v3/assets/bltb6530b271fddd0b1/blt01999f8d689659b8/5ee3f45856980540d9959600/V_AGENTS_512x512_Jett.png", badge="FIRSAT"),
            Product(title="Discord Nitro 3 Ay", desc="Global aktifleşir.", price=45, seller="Nitrocu", category="Discord", image_url="https://logos-world.net/wp-content/uploads/2020/12/Discord-Logo.png", badge="HIZLI"),
            Product(title="Steam Random Key", desc="Oyun garantili.", price=10, seller="KeyStore", category="Steam", image_url="https://upload.wikimedia.org/wikipedia/commons/thumb/8/83/Steam_icon_logo.svg/2048px-Steam_icon_logo.svg.png", badge="YENİ")
        ]
        db.session.add_all(products)
        db.session.commit()

with app.app_context():
    db.create_all()
    create_dummy_data()

# --- ROTALAR ---
@app.route('/')
@app.route('/kategori/<string:cat_name>')
def index(cat_name=None):
    if cat_name:
        products = Product.query.filter_by(category=cat_name).all()
        active_cat = cat_name
    else:
        products = Product.query.all()
        active_cat = "Tümü"
    return render_template('market.html', products=products, active_cat=active_cat)


        
@app.route('/buy/<int:id>')
def buy(id):
    if 'user' not in session:
        flash("Giriş yapmalısın!", "error")
        return redirect(url_for('login'))
    
    product = Product.query.get(id)
    buyer = User.query.filter_by(username=session['user']).first()
    seller = User.query.filter_by(username=product.seller).first()

    # Kendi ürününü almayı engelle
    if buyer.username == product.seller:
        flash("Kendi ürününü alamazsın!", "error")
        return redirect(url_for('index'))

    if buyer.tcoin >= product.price:
        # 1. PARA TRANSFERİ (Senin cüzdandan satıcıya)
        buyer.tcoin -= product.price
        if seller:
            seller.tcoin += product.price
        
        # 2. SATICIYA GİDEN RESMİ BİLDİRİM (SİSTEM ADIYLA)
        bildirim_saticiya = Message(
            sender="SİSTEM",
            receiver=product.seller,
            content=f"🔔 SATIŞ: '{product.title}' ilanınız {buyer.username} tarafından {product.price} TC'ye alındı. Bakiyeniz güncellendi."
        )
        
        # 3. ALICIYA (SANA) GİDEN ONAY BİLDİRİMİ (SİSTEM ADIYLA)
        bildirim_aliciya = Message(
            sender="SİSTEM",
            receiver=buyer.username,
            content=f"✅ ONAY: '{product.title}' ürününü başarıyla aldınız. {product.price} TC ödendi. Satıcı: {product.seller}"
        )

        # 4. OTOMATİK SOHBET MESAJI (SENİN ADINA SATICIYA GİDER)
        otomatik_sohbet = Message(
            sender=buyer.username,
            receiver=product.seller,
            content=f"Selam kanka, '{product.title}' ilanını satın aldım. Teslimat bekliyorum!"
        )
        
        # Hepsini veritabanına ekle
        db.session.add(bildirim_saticiya)
        db.session.add(bildirim_aliciya)
        db.session.add(otomatik_sohbet)
        db.session.commit()
        
        # Session üzerindeki bakiyeni güncelle (sayfa yenilenmeden görünmesi için)
        session['tcoin'] = buyer.tcoin 
        
        flash(f"Satın alma başarılı! Bildirimleri ve Mesajları kontrol et.", "success")
        return redirect(url_for('mesajlar')) 
    else:
        flash("Yetersiz bakiye kanka!", "error")
    
    return redirect(url_for('index'))

@app.route('/mesajlar')
@app.route('/mesajlar/<string:other_user>')
def mesajlar(other_user=None):
    if 'user' not in session: return redirect(url_for('login'))
    user = session['user']

    # 1. SOL TARAF: Konuştuğumuz kişilerin listesini bul (Tekil isimler)
    # Kendisinin gönderdiği veya aldığı, SİSTEM olmayan mesajlardaki tüm kullanıcılar
    sent_to = db.session.query(Message.receiver).filter(Message.sender == user, Message.receiver != "SİSTEM").distinct().all()
    received_from = db.session.query(Message.sender).filter(Message.receiver == user, Message.sender != "SİSTEM").distinct().all()
    
    # İsimleri birleştir ve set yaparak kopyaları sil
    chat_partners = list(set([u[0] for u in sent_to] + [u[0] for u in received_from]))

    # 2. SAĞ TARAF: Eğer bir kullanıcı seçildiyse onunla olan mesajları getir
    messages = []
    if other_user:
        messages = Message.query.filter(
            ((Message.sender == user) & (Message.receiver == other_user)) |
            ((Message.sender == other_user) & (Message.receiver == user))
        ).order_by(Message.timestamp.asc()).all()

    return render_template('mesajlar.html', 
                           chat_partners=chat_partners, 
                           messages=messages, 
                           selected_user=other_user)

@app.route('/mesaj-gonder', methods=['POST'])
def mesaj_gonder():
    if 'user' not in session: return redirect(url_for('login'))
    yeni = Message(
        sender=session['user'],
        receiver=request.form['receiver'],
        content=request.form['content']
    )
    db.session.add(yeni)
    db.session.commit()
    flash("Mesajın başarıyla iletildi!", "success")
    return redirect(url_for('mesajlar'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = User.query.filter_by(username=request.form['username'], password=request.form['password']).first()
        if user:
            session['user'] = user.username
            session['tcoin'] = user.tcoin
            return redirect(url_for('index'))
        flash("Hatalı kullanıcı adı veya şifre!", "error")
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        user_name = request.form['username']
        if User.query.filter_by(username=user_name).first():
            flash("Bu kullanıcı adı zaten alınmış!", "error")
        else:
            new_user = User(username=user_name, password=request.form['password'])
            db.session.add(new_user)
            db.session.commit()
            flash("Kayıt başarılı, 500 TC yüklendi!", "success")
            return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/ilan-ver', methods=['GET', 'POST'])
def ilan_ver():
    if 'user' not in session: return redirect(url_for('login'))
    if request.method == 'POST':
        hazir_resimler = {
            "Valorant": "https://img.yt/valorant_banner.jpg",
            "Discord": "https://logos-world.net/wp-content/uploads/2020/12/Discord-Logo.png",
            "Steam": "https://upload.wikimedia.org/wikipedia/commons/thumb/8/83/Steam_icon_logo.svg/2048px-Steam_icon_logo.svg.png",
            "Minecraft": "https://static.wikia.nocookie.net/minecraft_gamepedia/images/4/44/Grass_Block_JE7_BE6.png"
        }
        kat = request.form.get('category')
        resim = request.form.get('custom_image') or hazir_resimler.get(kat, "https://via.placeholder.com/300x150")
        
        yeni = Product(
            title=request.form['title'],
            desc=request.form['desc'],
            price=int(request.form['price']),
            seller=session['user'],
            category=kat,
            image_url=resim
        )
        db.session.add(yeni)
        db.session.commit()
        flash("İlanın başarıyla eklendi!", "success")
        return redirect(url_for('index'))
    return render_template('ilan_ver.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)