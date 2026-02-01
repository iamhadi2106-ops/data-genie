# 🧞‍♂️ DataGenie: Premium AI SQL Assistant

DataGenie is a high-performance, AI-powered SQL assistant that transforms natural language questions into executable SQLite queries. Featuring a stunning **Glassmorphism UI**, it provides a seamless bridge between you and your data.

## ✨ Premium Features

- **🌐 Stunning UI**: Modern Glassmorphism aesthetic with mesh gradients, blur effects, and fluid layouts.
- **📚 Multi-Format Support**:
  - **Databases**: `.db`, `.sqlite`
  - **Spreadsheets**: `.csv`, `.xlsx`, `.xls`
  - **Text/Code**: `.tsv`, `.txt`, `.py` (automatically detected delimiters)
- **🧠 Natural Language to SQL**: Powered by **Groq** (Llama 3.3/3.1) for lightning-fast inference.
- **👀 Data Preview**: Instant raw data previews to verify parsing integrity.
- **🔧 Expert Diagnostics**: Built-in API connection tester and schema visualizer.
- **🌍 Full Multilingual Support**: Capable of understanding and responding in any language (English, Spanish, Hindi, Urdu, Arabic, and more).

## 🚀 Getting Started

### Prerequisites
- **Python 3.9+**
- **Groq API Key**: Get it at [console.groq.com](https://console.groq.com)

### Installation

1. **Clone the repo:**
   ```bash
   git clone https://github.com/your-username/datagenie.git
   cd datagenie
   ```

2. **Setup virtual environment:**
   ```bash
   python -m venv venv
   source venv/bin/activate  # Windows: venv\\Scripts\\activate
   ```

3. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Environment Configuration:**
   Create a `.env` file:
   ```env
   GROQ_API_KEY=gsk_your_key_here
   ```

### Running the App

```bash
streamlit run app.py
```

## 🛠️ Built With

- **Streamlit** - For the interactive web interface.
- **LangChain** - Orchestrating LLM interactions.
- **Groq** - Extreme-speed AI inference. 
- **Pandas** - Robust data processing.

## 📜 License

Distributed under the MIT License.

---
*Developed with ❤️ by the DataGenie Team*
