from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_mysqldb import MySQL
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = 'your_secret_key_here'

app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'isha@123'
app.config['MYSQL_DB'] = 'ecommerce_db'
app.config['MYSQL_PORT'] = 3306
app.config['MYSQL_CURSORCLASS'] = 'DictCursor'

mysql = MySQL(app)

# ── Home: product listing ─────────────────────────────────
@app.route('/')
def index():
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM products WHERE stock > 0")
    products = cur.fetchall()
    cur.close()
    return render_template('index.html', products=products)

# ── Product detail ─────────────────────────────────────────
@app.route('/product/<int:id>')
def product(id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM products WHERE id = %s", (id,))
    product = cur.fetchone()
    cur.close()
    if not product:
        flash('Product not found.')
        return redirect(url_for('index'))
    return render_template('product.html', product=product)

# ── Register ───────────────────────────────────────────────
@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name     = request.form['name']
        email    = request.form['email']
        password = generate_password_hash(request.form['password'])
        cur = mysql.connection.cursor()
        try:
            cur.execute("INSERT INTO users (name, email, password) VALUES (%s, %s, %s)",
                        (name, email, password))
            mysql.connection.commit()
            flash('Account created! Please login.', 'success')
            return redirect(url_for('login'))
        except:
            flash('Email already registered.', 'danger')
        finally:
            cur.close()
    return render_template('register.html')

# ── Login ──────────────────────────────────────────────────
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email    = request.form['email']
        password = request.form['password']
        cur = mysql.connection.cursor()
        cur.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cur.fetchone()
        cur.close()
        if user and check_password_hash(user['password'], password):
            session['user_id']   = user['id']
            session['user_name'] = user['name']
            flash(f"Welcome back, {user['name']}!", 'success')
            return redirect(url_for('index'))
        flash('Invalid email or password.', 'danger')
    return render_template('login.html')

# ── Logout ─────────────────────────────────────────────────
@app.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'info')
    return redirect(url_for('index'))

# ── Cart ───────────────────────────────────────────────────
@app.route('/cart')
def cart():
    cart_items = session.get('cart', {})
    products   = []
    total      = 0
    if cart_items:
        cur = mysql.connection.cursor()
        for pid, qty in cart_items.items():
            cur.execute("SELECT * FROM products WHERE id = %s", (pid,))
            p = cur.fetchone()
            if p:
                p['quantity'] = qty
                p['subtotal'] = float(p['price']) * qty
                total        += p['subtotal']
                products.append(p)
        cur.close()
    return render_template('cart.html', products=products, total=total)

@app.route('/cart/add/<int:id>')
def add_to_cart(id):
    cart = session.get('cart', {})
    cart[str(id)] = cart.get(str(id), 0) + 1
    session['cart'] = cart
    flash('Added to cart!', 'success')
    return redirect(request.referrer or url_for('index'))

@app.route('/cart/remove/<int:id>')
def remove_from_cart(id):
    cart = session.get('cart', {})
    cart.pop(str(id), None)
    session['cart'] = cart
    return redirect(url_for('cart'))

# ── Place order ────────────────────────────────────────────
@app.route('/place_order', methods=['POST'])
def place_order():
    if 'user_id' not in session:
        flash('Please login to place an order.', 'warning')
        return redirect(url_for('login'))
    cart = session.get('cart', {})
    if not cart:
        flash('Your cart is empty.', 'warning')
        return redirect(url_for('cart'))

    cur = mysql.connection.cursor()
    total = 0
    items = []
    for pid, qty in cart.items():
        cur.execute("SELECT * FROM products WHERE id = %s", (pid,))
        p = cur.fetchone()
        if p:
            subtotal = float(p['price']) * qty
            total   += subtotal
            items.append((int(pid), qty, float(p['price'])))

    cur.execute("INSERT INTO orders (user_id, total_price) VALUES (%s, %s)",
                (session['user_id'], total))
    order_id = cur.lastrowid
    for pid, qty, price in items:
        cur.execute("INSERT INTO order_items (order_id, product_id, quantity, price) VALUES (%s,%s,%s,%s)",
                    (order_id, pid, qty, price))
        cur.execute("UPDATE products SET stock = stock - %s WHERE id = %s", (qty, pid))

    mysql.connection.commit()
    cur.close()
    session.pop('cart', None)
    flash('Order placed successfully!', 'success')
    return redirect(url_for('orders'))

# ── Orders ─────────────────────────────────────────────────
@app.route('/orders')
def orders():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT o.id, o.total_price, o.status, o.created_at,
               GROUP_CONCAT(p.name SEPARATOR ', ') AS items
        FROM orders o
        JOIN order_items oi ON o.id = oi.order_id
        JOIN products p ON oi.product_id = p.id
        WHERE o.user_id = %s
        GROUP BY o.id ORDER BY o.created_at DESC
    """, (session['user_id'],))
    orders = cur.fetchall()
    cur.close()
    return render_template('orders.html', orders=orders)

if __name__ == '__main__':
    app.run(debug=True)