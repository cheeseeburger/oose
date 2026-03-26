from flask import Flask, render_template, request, redirect, url_for, session, flash
import pandas as pd
import os

app = Flask(__name__)
app.secret_key = 'super_secret_key_for_testing'

# --- DATABASE SETUP ---
users = {}
notes_db = {}
note_id_counter = 1

def load_users():
    if not os.path.exists('users.xlsx'):
        print("Warning: users.xlsx not found. Please ensure it is in the same folder.")
        return
    
    try:
        df = pd.read_excel('users.xlsx')
        for index, row in df.iterrows():
            clean_username = str(row['Username']).strip()
            users[clean_username] = {
                'id': int(row['User ID']),
                'password': str(row['Password']).strip(),
                'role': str(row['Role']).strip()
            }
        print("Successfully loaded users from the Excel sheet!")
    except Exception as e:
        print(f"Error reading Excel file: {e}")

load_users()

# --- AUTHENTICATION (Unchanged) ---
@app.route('/', methods=['GET', 'POST'])
def login():
    if 'username' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        action = request.form.get('action')
        username = request.form.get('username').strip()
        password = request.form.get('password').strip()
        
        if action == 'login':
            if username in users and users[username]['password'] == password:
                session['username'] = username
                return redirect(url_for('dashboard'))
            flash("Invalid credentials. Try again.")
            
        elif action == 'register':
            if username not in users:
                new_id = len(users) + 1
                users[username] = {'id': new_id, 'password': password, 'role': 'User'}
                session['username'] = username
                return redirect(url_for('dashboard'))
            flash("Username already exists.")
            
    return render_template('index.html')

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect(url_for('login'))

# --- DASHBOARD & ADVANCED NOTES ---
@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
        
    current_user = session['username']
    my_notes = []
    shared_notes = []
    public_notes = []
    
    for nid, note in notes_db.items():
        if note['owner'] == current_user:
            my_notes.append({'id': nid, **note})
        elif current_user in note['collaborators']:
            # Pass along their specific permission level (view or edit)
            shared_notes.append({'id': nid, 'my_permission': note['collaborators'][current_user], **note})
        elif note['visibility'] == 'public':
            # Only show public notes if the user isn't already the owner or a direct collaborator
            public_notes.append({'id': nid, **note})
            
    return render_template('dashboard.html', 
                           username=current_user, 
                           my_notes=my_notes, 
                           shared_notes=shared_notes, 
                           public_notes=public_notes,
                           all_users=list(users.keys()))

@app.route('/add_note', methods=['POST'])
def add_note():
    global note_id_counter
    title = request.form.get('title')
    content = request.form.get('content')
    visibility = request.form.get('visibility') # 'private' or 'public'
    owner = session['username']
    
    # Collaborators is now a dictionary: {'username': 'view/edit'}
    notes_db[note_id_counter] = {
        'title': title, 
        'content': content, 
        'owner': owner, 
        'visibility': visibility,
        'collaborators': {} 
    }
    note_id_counter += 1
    return redirect(url_for('dashboard'))

@app.route('/edit_note/<int:note_id>', methods=['POST'])
def edit_note(note_id):
    if note_id in notes_db:
        note = notes_db[note_id]
        current_user = session['username']
        
        # Check permissions: Is owner OR has 'edit' permission
        is_owner = current_user == note['owner']
        has_edit_perm = current_user in note['collaborators'] and note['collaborators'][current_user] == 'edit'
        
        if is_owner or has_edit_perm:
            note['title'] = request.form.get('title')
            note['content'] = request.form.get('content')
            # Only owner can change visibility
            if is_owner:
                note['visibility'] = request.form.get('visibility', note['visibility'])
        else:
            flash("You do not have permission to edit this note.")
            
    return redirect(url_for('dashboard'))

# --- ADVANCED COLLABORATION (Search & Permissions) ---
@app.route('/share_note/<int:note_id>', methods=['POST'])
def share_note(note_id):
    if note_id in notes_db:
        note = notes_db[note_id]
        if session['username'] == note['owner']:
            collaborator = request.form.get('collaborator_username').strip()
            permission_level = request.form.get('permission_level')
            
            if collaborator in users and collaborator != note['owner']:
                # Set or update the user's permission
                note['collaborators'][collaborator] = permission_level
            else:
                flash(f"User '{collaborator}' not found.")
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(debug=True)