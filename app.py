from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
import os
import tempfile
import uuid
from datetime import datetime

# Try importing optional packages
try:
    import pyttsx3
    PYTTSX3_AVAILABLE = True
except ImportError:
    PYTTSX3_AVAILABLE = False
    print("pyttsx3 not available")

try:
    from gtts import gTTS
    GTTS_AVAILABLE = True
except ImportError:
    GTTS_AVAILABLE = False
    print("gTTS not available")

try:
    import docx
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False
    print("python-docx not available")

app = Flask(__name__)
CORS(app)

# Configuration
UPLOAD_FOLDER = 'uploads'
AUDIO_OUTPUT_FOLDER = 'audio_output'

# Ensure directories exist
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
os.makedirs(AUDIO_OUTPUT_FOLDER, exist_ok=True)

@app.route('/')
def index():
    return jsonify({
        'message': 'EchoVerse API is running!',
        'version': '1.0.0',
        'services': {
            'gtts': GTTS_AVAILABLE,
            'pyttsx3': PYTTSX3_AVAILABLE,
            'docx': DOCX_AVAILABLE
        }
    })

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    try:
        file_id = str(uuid.uuid4())
        file_extension = file.filename.rsplit('.', 1)[1].lower()
        file_path = os.path.join(UPLOAD_FOLDER, f"{file_id}.{file_extension}")
        file.save(file_path)
        
        # Extract text
        if file_extension == 'txt':
            with open(file_path, 'r', encoding='utf-8') as f:
                text_content = f.read()
        elif file_extension == 'docx' and DOCX_AVAILABLE:
            doc = docx.Document(file_path)
            text_content = '\n'.join([paragraph.text for paragraph in doc.paragraphs])
        else:
            return jsonify({'error': 'Unsupported file format'}), 400
        
        return jsonify({
            'file_id': file_id,
            'text_content': text_content,
            'word_count': len(text_content.split())
        })
    
    except Exception as e:
        return jsonify({'error': f'File processing failed: {str(e)}'}), 500

@app.route('/rewrite', methods=['POST'])
def rewrite_text():
    try:
        data = request.get_json()
        text = data.get('text', '')
        tone = data.get('tone', 'neutral')
        
        if not text:
            return jsonify({'error': 'No text provided'}), 400
        
        # Simple tone adjustments
        tone_adjustments = {
            'neutral': lambda t: t,
            'suspenseful': lambda t: t.replace('.', '...').replace(',', ', with growing tension,'),
            'inspiring': lambda t: t.replace('can', 'will').replace('.', '! '),
            'dramatic': lambda t: t.replace('said', 'declared').replace('was', 'stood as'),
            'cheerful': lambda t: t.replace('good', 'wonderful').replace('.', '! '),
            'melancholic': lambda t: t.replace('.', '... with a heavy sigh.')
        }
        
        rewriter = tone_adjustments.get(tone, tone_adjustments['neutral'])
        rewritten_text = rewriter(text)
        
        return jsonify({
            'original_text': text,
            'rewritten_text': rewritten_text,
            'tone': tone
        })
    
    except Exception as e:
        return jsonify({'error': f'Text rewriting failed: {str(e)}'}), 500

@app.route('/synthesize', methods=['POST'])
def synthesize_speech():
    try:
        data = request.get_json()
        text = data.get('text', '')
        voice = data.get('voice', 'lisa')
        speed = float(data.get('speed', 1.0))
        
        if not text:
            return jsonify({'error': 'No text provided'}), 400
        
        audio_id = str(uuid.uuid4())
        
        # Try gTTS first (requires internet)
        if GTTS_AVAILABLE:
            try:
                tts = gTTS(text=text, lang='en', slow=(speed < 0.8))
                audio_filename = f"{audio_id}.mp3"
                audio_path = os.path.join(AUDIO_OUTPUT_FOLDER, audio_filename)
                tts.save(audio_path)
                
                return jsonify({
                    'audio_id': audio_id,
                    'audio_url': f'/audio/{audio_id}',
                    'download_url': f'/download/{audio_id}',
                    'service_used': 'gtts'
                })
            except Exception as e:
                print(f"gTTS failed: {e}")
        
        # Fallback to pyttsx3
        if PYTTSX3_AVAILABLE:
            try:
                engine = pyttsx3.init()
                rate = int(200 * speed)
                engine.setProperty('rate', rate)
                
                audio_filename = f"{audio_id}.wav"
                audio_path = os.path.join(AUDIO_OUTPUT_FOLDER, audio_filename)
                engine.save_to_file(text, audio_path)
                engine.runAndWait()
                
                return jsonify({
                    'audio_id': audio_id,
                    'audio_url': f'/audio/{audio_id}',
                    'download_url': f'/download/{audio_id}',
                    'service_used': 'pyttsx3'
                })
            except Exception as e:
                print(f"pyttsx3 failed: {e}")
        
        return jsonify({'error': 'No TTS service available'}), 503
    
    except Exception as e:
        return jsonify({'error': f'Speech synthesis failed: {str(e)}'}), 500

@app.route('/audio/<audio_id>')
def stream_audio(audio_id):
    for ext in ['mp3', 'wav']:
        audio_path = os.path.join(AUDIO_OUTPUT_FOLDER, f"{audio_id}.{ext}")
        if os.path.exists(audio_path):
            return send_file(audio_path, mimetype=f'audio/{ext}')
    
    return jsonify({'error': 'Audio file not found'}), 404

@app.route('/download/<audio_id>')
def download_audio(audio_id):
    for ext in ['mp3', 'wav']:
        audio_path = os.path.join(AUDIO_OUTPUT_FOLDER, f"{audio_id}.{ext}")
        if os.path.exists(audio_path):
            return send_file(
                audio_path,
                as_attachment=True,
                download_name=f"echoverse_audiobook_{audio_id}.{ext}"
            )
    
    return jsonify({'error': 'Audio file not found'}), 404

if __name__ == '__main__':
    print("🎧 EchoVerse Backend Starting...")
    print(f"gTTS Available: {GTTS_AVAILABLE}")
    print(f"pyttsx3 Available: {PYTTSX3_AVAILABLE}")
    print(f"Document Processing: {DOCX_AVAILABLE}")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
