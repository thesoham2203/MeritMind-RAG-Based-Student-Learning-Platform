# College RAG Chatbot

**Offline, Exam-Oriented Academic Assistant for Diploma Engineering**

An AI-powered chatbot that answers questions **ONLY** from teacher-uploaded notes, designed specifically to help students score maximum marks in exams.

---

## 🎯 Key Features

- ✅ **100% Offline** - No internet required after setup
- ✅ **Syllabus-Strict** - Answers only from uploaded notes
- ✅ **Exam-Oriented** - Highlights keywords and exam tips
- ✅ **OCR Support** - Works with scanned PDFs
- ✅ **CPU-Only** - No GPU required
- ✅ **Subject-Wise** - Organized by academic subjects

---

## 📋 Requirements

### Hardware
- CPU: Intel i5 / Ryzen 5 or better
- RAM: 16 GB minimum (32 GB recommended)
- Storage: 10 GB free space
- OS: Windows 10/11 or Linux

### Software Prerequisites
1. **Python 3.10 or 3.11**
2. **Ollama** (for LLM) - [Download](https://ollama.ai)

---

## 🚀 Installation

### Step 1: Install Ollama
1. Download and install Ollama from https://ollama.ai
2. Open a terminal and pull the model:
   ```bash
   ollama pull qwen3:8b 
   ```
3. Start Ollama (it runs as a background service)

### Step 2: Set Up Python Environment
```bash
# Navigate to project directory
cd college_rag_chatbot

# Create virtual environment
python -m venv venv

# Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Step 3: Run the Application
```bash
# Start the server
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

### Step 4: Access the Application
Open your browser and go to: **http://localhost:8000**

---

## 👤 Default Login

- **Username:** `admin`
- **Password:** `admin123`

> ⚠️ **Change the default password in production!**

---

## 📖 Usage Guide

### For Teachers/Admins

1. **Login** with admin credentials
2. **Create a Subject** (e.g., DBMS, Computer Networks)
3. **Upload PDFs** - Both text-based and scanned PDFs are supported
4. Wait for processing (OCR if needed, then indexing)

### For Students

1. **Select a Subject** from the dropdown
2. **Ask Questions** in natural language
3. Receive **structured, exam-oriented answers** with:
   - Definition
   - Key Points
   - Important Keywords
   - Exam Tips

---

## 🏗️ Project Structure

```
college_rag_chatbot/
│
├── backend/
│   ├── main.py          # FastAPI application
│   ├── auth.py          # Authentication
│   ├── upload.py        # File upload handling
│   ├── ocr.py           # OCR processing
│   ├── ingest.py        # Text chunking & indexing
│   ├── query.py         # RAG pipeline
│   ├── models.py        # Database models
│   └── db.sqlite        # SQLite database
│
├── data/
│   └── subjects/        # Uploaded PDFs by subject
│
├── vectorstore/         # FAISS indexes
│
├── frontend/
│   ├── index.html       # Main UI
│   ├── styles.css       # Styling
│   └── app.js           # Frontend logic
│
└── requirements.txt     # Python dependencies
```

---

## 🔧 Technology Stack

| Component | Technology |
|-----------|------------|
| LLM | Ollama + Llama3:8B |
| Backend | FastAPI + Uvicorn |
| Database | SQLite |
| Vector Store | FAISS (CPU) |
| Embeddings | sentence-transformers (all-MiniLM-L6-v2) |
| OCR | PaddleOCR |
| PDF Processing | PyMuPDF + pdfplumber |
| Frontend | HTML + CSS + JavaScript |

---

## 🔒 Security Notes

- Change default admin password
- The system is designed for local/intranet use
- No data is sent to external servers
- All processing happens locally

---

## 🐛 Troubleshooting

### Ollama Not Found
```bash
# Make sure Ollama is running
ollama serve

# Pull the model if not downloaded
ollama pull llama3:8b
```

### OCR Issues
- First run downloads PaddleOCR models (~1 GB)
- Ensure enough disk space

### Memory Issues
- Close other applications
- Reduce `top_k` parameter in queries
- Consider upgrading RAM to 32 GB

---

## 📝 API Documentation

Once running, access the API docs at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

---

## 🔮 Future Enhancements

- [ ] Multi-language notes support
- [ ] Diagram-based answer extraction
- [ ] Voice input
- [ ] Analytics dashboard
- [ ] Distributed computing (Ray/MPI)
- [ ] Marks prediction

---

## 📄 License

This project is for educational purposes.

---

## 🤝 Support

For issues or questions, please create an issue in the repository.
