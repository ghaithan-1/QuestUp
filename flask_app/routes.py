from flask import current_app as app
from flask import render_template

@app.route('/<page>')
def route(page):
    return render_template(page)

@app.route('/')
def home():
    return render_template('home.html')

@app.route('/home')
def home_redirect():
    return render_template('home.html')

@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/register')
def register():
    return render_template('register.html')

@app.route('/profile')
def profile():
    return render_template('profile.html')

@app.route('/groups')
def groups():
    return render_template('groups.html')

@app.route('/logout')
def logout():
    return render_template('home.html')