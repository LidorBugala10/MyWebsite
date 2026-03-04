from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import sqlite3
import os
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'super_secret_sports_key'
DB_PATH = 'database.db'

def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    if not os.path.exists(DB_PATH):
        conn = get_db_connection()
        with app.open_resource('schema.sql', mode='r') as f:
            conn.cursor().executescript(f.read())
        
        # Seed initial data
        cursor = conn.cursor()
        
        # Create admin user
        admin_pass = generate_password_hash('admin')
        cursor.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)", 
                       ('admin', admin_pass, 'admin'))
        
        # Create tickets
        tickets = [
            # Football
            ('Football', 'Champions League: Real Madrid vs Man City', '2026-05-20 21:00', 'Santiago Bernabéu', 150.00, 50, '/static/images/champions_league.png'),
            ('Football', 'Premier League: Arsenal vs Liverpool', '2026-04-15 17:30', 'Emirates Stadium', 120.00, 30, '/static/images/premier_league.png'),
            ('Football', 'La Liga: El Clásico - Barcelona vs Real Madrid', '2026-03-30 20:00', 'Camp Nou', 200.00, 20, '/static/images/el_clasico.png'),
            
            # Basketball
            ('Basketball', 'NBA Finals: Lakers vs Celtics', '2026-06-10 19:30', 'Crypto.com Arena', 250.00, 40, '/static/images/nba_finals.png'),
            ('Basketball', 'EuroLeague: Olympiacos vs Panathinaikos', '2026-04-05 21:15', 'SEF Stadium', 90.00, 60, '/static/images/euroleague.png'),
            ('Basketball', 'NBA: Warriors vs Suns', '2026-03-22 18:00', 'Chase Center', 180.00, 25, '/static/images/nba_warriors.png')
        ]
        cursor.executemany("INSERT INTO tickets (sport, title, event_date, venue, price, stock, image_url) VALUES (?, ?, ?, ?, ?, ?, ?)", tickets)
        
        conn.commit()
        conn.close()

# Routes
@app.route('/')
def index():
    conn = get_db_connection()
    featured_tickets = conn.execute('SELECT * FROM tickets LIMIT 3').fetchall()
    conn.close()
    return render_template('index.html', tickets=featured_tickets)

@app.route('/catalog')
def catalog():
    sport = request.args.get('sport')
    conn = get_db_connection()
    if sport:
        tickets = conn.execute('SELECT * FROM tickets WHERE sport = ?', (sport,)).fetchall()
    else:
        tickets = conn.execute('SELECT * FROM tickets').fetchall()
    conn.close()
    return render_template('catalog.html', tickets=tickets, current_sport=sport)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        conn = get_db_connection()
        user = conn.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()
        conn.close()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash('Login successful!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'danger')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        hashed_password = generate_password_hash(password)
        
        conn = get_db_connection()
        try:
            conn.execute('INSERT INTO users (username, password) VALUES (?, ?)', (username, hashed_password))
            conn.commit()
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists', 'danger')
        finally:
            conn.close()
    return render_template('login.html', register=True)

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('index'))

@app.route('/cart/add', methods=['POST'])
def add_to_cart():
    ticket_id = request.form.get('ticket_id')
    if 'cart' not in session:
        session['cart'] = {}
    
    cart = session['cart']
    cart[ticket_id] = cart.get(ticket_id, 0) + 1
    session['cart'] = cart
    return jsonify({'status': 'success', 'cart_count': sum(cart.values())})

@app.route('/cart')
def view_cart():
    cart = session.get('cart', {})
    conn = get_db_connection()
    items = []
    total = 0
    for ticket_id, quantity in cart.items():
        ticket = conn.execute('SELECT * FROM tickets WHERE id = ?', (ticket_id,)).fetchone()
        if ticket:
            item_total = ticket['price'] * quantity
            total += item_total
            items.append({
                'id': ticket['id'],
                'title': ticket['title'],
                'price': ticket['price'],
                'quantity': quantity,
                'item_total': item_total
            })
    conn.close()
    return render_template('cart.html', items=items, total=total)

@app.route('/cart/remove', methods=['POST'])
def remove_from_cart():
    ticket_id = request.form.get('ticket_id')
    cart = session.get('cart', {})
    if ticket_id in cart:
        del cart[ticket_id]
        session['cart'] = cart
    return redirect(url_for('view_cart'))

@app.route('/checkout', methods=['GET'])
def checkout():
    if 'user_id' not in session:
        flash('Please login to checkout', 'warning')
        return redirect(url_for('login'))
    
    cart = session.get('cart', {})
    if not cart:
        flash('Your cart is empty', 'warning')
        return redirect(url_for('index'))

    conn = get_db_connection()
    items = []
    total = 0
    for ticket_id, quantity in cart.items():
        ticket = conn.execute('SELECT * FROM tickets WHERE id = ?', (ticket_id,)).fetchone()
        if ticket:
            item_total = ticket['price'] * quantity
            total += item_total
            items.append({
                'id': ticket['id'],
                'image_url': ticket['image_url'],
                'title': ticket['title'],
                'price': ticket['price'],
                'quantity': quantity,
                'item_total': item_total
            })
    conn.close()
    return render_template('checkout.html', items=items, total=total)

@app.route('/process_checkout', methods=['POST'])
def process_checkout():
    if 'user_id' not in session:
        flash('Please login to checkout', 'warning')
        return redirect(url_for('login'))
    
    cart = session.get('cart', {})
    if not cart:
        flash('Your cart is empty', 'warning')
        return redirect(url_for('index'))
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    total_amount = 0
    items_to_buy = []
    
    # Check stock and calculate total
    for ticket_id, quantity in cart.items():
        ticket = cursor.execute('SELECT * FROM tickets WHERE id = ?', (ticket_id,)).fetchone()
        if not ticket or ticket['stock'] < quantity:
            flash(f"Not enough stock for {ticket['title'] if ticket else 'ticket'}", 'danger')
            conn.close()
            return redirect(url_for('view_cart'))
        
        total_amount += ticket['price'] * quantity
        items_to_buy.append((ticket_id, quantity, ticket['price']))
    
    # Create order
    cursor.execute('INSERT INTO orders (user_id, total_amount) VALUES (?, ?)', (session['user_id'], total_amount))
    order_id = cursor.lastrowid
    
    # Insert order items and update stock
    for ticket_id, quantity, price in items_to_buy:
        cursor.execute('INSERT INTO order_items (order_id, ticket_id, quantity, price) VALUES (?, ?, ?, ?)',
                       (order_id, ticket_id, quantity, price))
        cursor.execute('UPDATE tickets SET stock = stock - ? WHERE id = ?', (quantity, ticket_id))
    
    conn.commit()
    conn.close()
    
    session.pop('cart', None)
    flash('Purchase successful! Enjoy the game!', 'success')
    return redirect(url_for('thank_you'))

@app.route('/thank_you')
def thank_you():
    return render_template('thank_you.html')

@app.route('/orders')
def orders():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    conn = get_db_connection()
    user_orders = conn.execute('''
        SELECT o.id, o.total_amount, o.status, o.created_at
        FROM orders o
        WHERE o.user_id = ?
        ORDER BY o.created_at DESC
    ''', (session['user_id'],)).fetchall()
    
    orders_with_items = []
    for order in user_orders:
        items = conn.execute('''
            SELECT oi.quantity, oi.price, t.title
            FROM order_items oi
            JOIN tickets t ON oi.ticket_id = t.id
            WHERE oi.order_id = ?
        ''', (order['id'],)).fetchall()
        orders_with_items.append({'details': order, 'items': items})
    
    conn.close()
    return render_template('orders.html', user_orders=orders_with_items)

@app.route('/order/cancel', methods=['POST'])
def cancel_order():
    order_id = request.form.get('order_id')
    conn = get_db_connection()
    cursor = conn.cursor()
    
    order = cursor.execute('SELECT * FROM orders WHERE id = ? AND user_id = ? AND status = "completed"', 
                           (order_id, session['user_id'])).fetchone()
    
    if order:
        # Update order status
        cursor.execute('UPDATE orders SET status = "cancelled" WHERE id = ?', (order_id,))
        
        # Restore stock
        items = cursor.execute('SELECT ticket_id, quantity FROM order_items WHERE order_id = ?', (order_id,)).fetchall()
        for item in items:
            cursor.execute('UPDATE tickets SET stock = stock + ? WHERE id = ?', (item['quantity'], item['ticket_id']))
        
        conn.commit()
        flash('Order cancelled successfully.', 'info')
    else:
        flash('Order cannot be cancelled.', 'danger')
        
    conn.close()
    return redirect(url_for('orders'))

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
