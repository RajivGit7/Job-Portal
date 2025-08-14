import os
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.utils import secure_filename
from pymongo import MongoClient
from bson.objectid import ObjectId

# -------------------------------
# Flask App Setup
# -------------------------------
app = Flask(__name__)
app.secret_key = "your_secret_key"  # replace with random string
UPLOAD_FOLDER = 'static/uploads'
ALLOWED_EXTENSIONS = {'pdf', 'doc', 'docx'}
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

# -------------------------------
# MongoDB Setup
# -------------------------------
MONGO_URI = "mongodb+srv:/"  # replace with your Atlas URI
client = MongoClient(MONGO_URI)
db = client['jobboard']
users_col = db['users']
jobs_col = db['jobs']
applications_col = db['applications']

# -------------------------------
# Helper Functions
# -------------------------------
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# -------------------------------
# Routes
# -------------------------------

@app.route('/')
def index():
    jobs = list(jobs_col.find())
    return render_template('index.html', jobs=jobs)

# ---------------- Search and job listing ----------------
@app.route('/jobs', methods=['GET'])
def jobs():
    query = request.args.get('q', '')
    if query:
        jobs_list = list(jobs_col.find({"title": {"$regex": query, "$options": "i"}}))
    else:
        jobs_list = list(jobs_col.find())
    return render_template('jobs.html', jobs=jobs_list, query=query)

@app.route('/job/<job_id>')
def job_detail(job_id):
    job = jobs_col.find_one({'_id': ObjectId(job_id)})
    return render_template('job_detail.html', job=job)

# ---------------- Authentication ----------------
@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        users_col.insert_one({
            'name': request.form['name'],
            'email': request.form['email'],
            'username': request.form['username'],
            'password': request.form['password'],
            'role': request.form['role']
        })
        flash("Registered successfully! Please login.")
        return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        user = users_col.find_one({
            'username': request.form['username'],
            'password': request.form['password']
        })
        if user:
            session['user'] = str(user['_id'])
            session['role'] = user['role']
            if user['role'] == 'employer':
                return redirect(url_for('employer_dashboard'))
            else:
                return redirect(url_for('candidate_dashboard'))
        flash("Invalid username or password")
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

# ---------------- Employer Dashboard ----------------
@app.route('/employer_dashboard', methods=['GET','POST'])
def employer_dashboard():
    if 'user' not in session or session.get('role') != 'employer':
        return redirect(url_for('login'))

    if request.method == 'POST':
        jobs_col.insert_one({
            'title': request.form['title'],
            'company': request.form['company'],
            'description': request.form['description'],
            'employer_id': ObjectId(session['user'])
        })
        flash("Job posted successfully!")

    posted_jobs = list(jobs_col.find({'employer_id': ObjectId(session['user'])}))
    
    # Fetch applications for these jobs
    job_ids = [job['_id'] for job in posted_jobs]
    applications = list(applications_col.find({'job_id': {'$in': job_ids}}))
    
    # Group applications by job (Fix 1: convert keys to strings)
    apps_by_job = {str(job['_id']): [app for app in applications if app['job_id'] == job['_id']] for job in posted_jobs}
    
    return render_template('employer_dashboard.html', posted_jobs=posted_jobs, apps_by_job=apps_by_job)

# ---------------- Candidate Dashboard ----------------
@app.route('/candidate_dashboard')
def candidate_dashboard():
    if 'user' not in session or session.get('role') != 'candidate':
        return redirect(url_for('login'))

    applications = list(applications_col.find({'candidate_id': ObjectId(session['user'])}))
    return render_template('candidate_dashboard.html', applications=applications)

# ---------------- Apply Job ----------------
@app.route('/apply/<job_id>', methods=['GET','POST'])
def apply(job_id):
    if 'user' not in session or session.get('role') != 'candidate':
        return redirect(url_for('login'))

    job = jobs_col.find_one({'_id': ObjectId(job_id)})

    if request.method == 'POST':
        if 'resume' not in request.files:
            flash("No file part")
            return redirect(request.url)
        file = request.files['resume']
        if file.filename == '':
            flash("No selected file")
            return redirect(request.url)
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            applications_col.insert_one({
                'job_id': ObjectId(job_id),
                'candidate_id': ObjectId(session['user']),
                'resume_file': filename
            })
            flash("Application submitted successfully!")

            # ----------------- Email Notification Placeholder -----------------
            # Use Flask-Mail or smtplib here if needed

            return redirect(url_for('candidate_dashboard'))
        flash("Invalid file type")
        return redirect(request.url)
    return render_template('apply.html', job=job)

# ---------------- Run App ----------------
if __name__ == '__main__':
    app.run(debug=True)
