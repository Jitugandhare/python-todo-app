from dotenv import load_dotenv

from flask import Flask, render_template, request, redirect, session, jsonify
from pymongo import MongoClient
from werkzeug.security import generate_password_hash, check_password_hash
import os
import requests

load_dotenv()
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "mysecret")

# MongoDB setup
client = MongoClient("mongodb://localhost:27017/")
db = client["todo_app_py"]
users_collection = db["users"]
tasks_collection = db["tasks"]

# Groq API setup
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
GROQ_MODEL = "openai/gpt-oss-120b"  

def ai_suggest_task(prompt):
    try:
        headers = {
            "Authorization": f"Bearer {GROQ_API_KEY}",
            "Content-Type": "application/json"
        }
        data = {
            "model": GROQ_MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.7
        }

        response = requests.post(GROQ_ENDPOINT, json=data, headers=headers)

       
        # print("Groq API response:", response.status_code, response.text)

        result = response.json()

        if response.status_code != 200 or 'choices' not in result:
            # Handle error gracefully
            error_msg = result.get("error", {}).get("message", "Unknown error from Groq API")
            print("Groq API error:", error_msg)
            return "AI Suggestion failed: " + error_msg

        return result['choices'][0]['message']['content'].strip()

    except Exception as e:
        print("Exception while calling Groq API:", str(e))
        return "AI Suggestion failed due to an internal error."


@app.route('/')
def home():
    if 'username' in session:
        user = users_collection.find_one({"username": session['username']})
        tasks = list(tasks_collection.find({"user_id": user['_id']}))
        return render_template("todo.html", tasks=tasks)
    return redirect('/login')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = generate_password_hash(request.form['password'])
        if users_collection.find_one({"username": username}):
            return "Username already exists"
        users_collection.insert_one({"username": username, "password": password})
        return redirect('/login')
    return render_template("register.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = users_collection.find_one({"username": request.form['username']})
        if user and check_password_hash(user['password'], request.form['password']):
            session['username'] = user['username']
            return redirect('/')
        return "Invalid credentials"
    return render_template("login.html")

@app.route('/logout')
def logout():
    session.pop('username', None)
    return redirect('/login')

@app.route('/add', methods=['POST'])
def add_task():
    task = request.form['task']
    user = users_collection.find_one({"username": session['username']})
    tasks_collection.insert_one({"task": task, "user_id": user['_id']})
    return redirect('/')

@app.route('/delete/<task_id>', methods=['POST'])
def delete_task(task_id):
    from bson.objectid import ObjectId
    tasks_collection.delete_one({"_id": ObjectId(task_id)})
    return redirect('/')

@app.route('/suggest', methods=['GET'])
def suggest():
    prompt = "Suggest a productive to-do task for a typical day"
    suggestion = ai_suggest_task(prompt)
    return jsonify({"suggestion": suggestion})

if __name__ == '__main__':
    app.run(debug=True)
