import os
import json
import traceback
from flask import Flask, render_template, request, jsonify, send_from_directory, Response

from generator import get_all_preset_papers, get_paper_by_id, generate_custom_paper, evaluate_student_answers

# Auto-detect whether templates/static are inside folders or in the root!
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATES_DIR = os.path.join(BASE_DIR, 'templates') if os.path.exists(os.path.join(BASE_DIR, 'templates', 'index.html')) else BASE_DIR
STATIC_DIR = os.path.join(BASE_DIR, 'static') if os.path.exists(os.path.join(BASE_DIR, 'static', 'css', 'styles.css')) else BASE_DIR

app = Flask(
    __name__,
    template_folder=TEMPLATES_DIR,
    static_folder=STATIC_DIR,
    static_url_path='/static'
)

# Route fallbacks for CSS and JS whether called from /styles.css or /static/css/styles.css
@app.route('/styles.css')
@app.route('/static/css/styles.css')
def serve_styles():
    if os.path.exists(os.path.join(BASE_DIR, 'static', 'css', 'styles.css')):
        return send_from_directory(os.path.join(BASE_DIR, 'static', 'css'), 'styles.css')
    return send_from_directory(BASE_DIR, 'styles.css')

@app.route('/main.js')
@app.route('/static/js/main.js')
def serve_main_js():
    if os.path.exists(os.path.join(BASE_DIR, 'static', 'js', 'main.js')):
        return send_from_directory(os.path.join(BASE_DIR, 'static', 'js'), 'main.js')
    return send_from_directory(BASE_DIR, 'main.js')

UPLOAD_FOLDER = os.path.join(BASE_DIR, 'uploads')
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

PAPERS_STORE_FILE = os.path.join(BASE_DIR, 'created_papers_store.json')

def load_stored_papers():
    if os.path.exists(PAPERS_STORE_FILE):
        try:
            with open(PAPERS_STORE_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_stored_paper(paper):
    papers = load_stored_papers()
    papers[paper['id']] = paper
    try:
        with open(PAPERS_STORE_FILE, 'w', encoding='utf-8') as f:
            json.dump(papers, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("Storage notice:", e)

CREATED_PAPERS = load_stored_papers()

def retrieve_paper(paper_id):
    if paper_id in CREATED_PAPERS:
        return CREATED_PAPERS[paper_id]
    stored = load_stored_papers()
    if paper_id in stored:
        CREATED_PAPERS[paper_id] = stored[paper_id]
        return stored[paper_id]
    return get_paper_by_id(paper_id)

@app.route('/')
def index():
    papers = get_all_preset_papers()
    return render_template('index.html', papers=papers)

@app.route('/paper/<paper_id>')
def view_paper(paper_id):
    paper = retrieve_paper(paper_id)
    if not paper:
        return "Exam Paper Not Found", 404
    view_mode = request.args.get('mode', 'interactive')
    return render_template('paper_view.html', paper=paper, mode=view_mode)

@app.route('/api/generate', methods=['POST'])
def api_generate():
    data = request.get_json() or {}
    difficulty = data.get('difficulty', 'standard')
    new_paper = generate_custom_paper(difficulty=difficulty)
    CREATED_PAPERS[new_paper['id']] = new_paper
    save_stored_paper(new_paper)
    return jsonify({
        "status": "success",
        "paper_id": new_paper['id'],
        "title": new_paper['title'],
        "difficulty_label": new_paper['difficulty_label']
    })

@app.route('/api/submit_evaluation', methods=['POST'])
def api_submit_evaluation():
    data = request.get_json() or {}
    paper_id = data.get('paper_id')
    responses = data.get('responses', {})
    eval_result = evaluate_student_answers(paper_id, responses)
    return jsonify({"status": "success", "result": eval_result})

@app.route('/api/upload_answer_image', methods=['POST'])
def api_upload_answer_image():
    if 'answer_photo' not in request.files:
        return jsonify({"status": "error", "message": "No file part in request"}), 400
    file = request.files['answer_photo']
    if file.filename == '':
        return jsonify({"status": "error", "message": "No file selected"}), 400

    paper_id = request.form.get('paper_id', 'general')
    exercise_id = request.form.get('exercise_id', 'ex5')
    notes = request.form.get('notes', '')

    from werkzeug.utils import secure_filename
    safe_name = secure_filename(file.filename)
    filename = f"{paper_id}_{exercise_id}_{safe_name}"
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(save_path)

    rel_url = f"/uploads/{filename}"
    return jsonify({
        "status": "success",
        "file_url": rel_url,
        "filename": filename
    })

@app.route('/uploads/<path:filename>')
def serve_uploads(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/paper/<paper_id>/mark_scheme')
def paper_mark_scheme(paper_id):
    paper = retrieve_paper(paper_id)
    if not paper:
        return "Exam Paper Not Found", 404
    return render_template('cambridge_mark_scheme.html', paper=paper)

@app.route('/paper/<paper_id>/official_booklet')
def official_booklet(paper_id):
    paper = retrieve_paper(paper_id)
    if not paper:
        return "Exam Paper Not Found", 404
    return render_template('cambridge_official_booklet.html', paper=paper)

@app.route('/guide')
@app.route('/syllabus')
def syllabus_guide():
    return render_template('syllabus_guide.html')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 10000))
    app.run(host='0.0.0.0', port=port, debug=False)
