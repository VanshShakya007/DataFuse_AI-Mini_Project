# DataFuse AI - Automated Data Analysis and Preprocessing Platform

A Flask web application where you upload a tabular dataset (CSV, Excel, JSON, TSV, TXT), analyse it,
draw charts, clean and preprocess it, engineer features, get machine learning algorithm
recommendations, and download the cleaned data. Everything runs locally and is free.

**Stack:** HTML, CSS, vanilla JavaScript | Python Flask | Pandas, NumPy | Plotly | scikit-learn

## 1. Installation (Windows / Mac / Linux)

Python 3.9 or newer is required.

```bash
git clone <your-github-repo-url>
cd DataFuse-AI

# create a virtual environment
python -m venv venv

# activate it
venv\Scripts\activate          # Windows (CMD / PowerShell)
source venv/bin/activate       # Mac / Linux

pip install -r requirements.txt
```

## 2. Run

```bash
python app.py
```

Open **http://127.0.0.1:5000** in your browser. Stop the server with `Ctrl + C`.

## 3. Folder structure

```
DataFuse-AI/
├── app.py                      Flask routes (connects browser <-> Python modules)
├── requirements.txt
├── templates/index.html        The single web page (all 7 sections)
├── static/css/style.css        Styling
├── static/js/script.js         Frontend logic (fetch calls, tables, charts)
├── modules/
│   ├── file_handler.py         Read CSV / Excel / JSON / TSV / TXT into a DataFrame
│   ├── profiling.py            Missing values, duplicates, statistics, report text
│   ├── eda.py                  Plotly charts (histogram, bar, box, scatter, heatmap)
│   ├── preprocessing.py        Missing values, duplicates, outliers, encoding, scaling
│   ├── feature_engineering.py  Date parts, new features, constant / correlated columns
│   └── ml_recommendation.py    Classification vs regression + algorithm advice + quick test
├── sample_data/                Test files (csv, tsv, json, xlsx with 2 sheets)
├── uploads/                    Uploaded files are saved here
└── outputs/                    Generated downloads are saved here
```

## 4. How to test every feature (use `sample_data/sample_sales.csv`)

| # | Feature | What to do | What you should see |
|---|---------|-----------|---------------------|
| 1 | Upload | Dashboard -> choose `sample_sales.csv` -> **Upload and analyse** | Green message, file name/format/rows/columns cards, preview table |
| 2 | Excel sheets | Upload `sample_sales.xlsx` | A worksheet dropdown appears (Sales, Small). Pick one -> **Load worksheet** |
| 3 | Other formats | Upload `.tsv` and `.json` samples | Same 206 rows x 13 columns |
| 4 | Validation | Upload any `.pdf` or `.exe` | Red error: unsupported file type |
| 5 | Profiling | **Data Profiling** | 206 rows, 13 columns, 33 missing cells, 6 duplicate rows, constant column `currency`, statistics tables |
| 6 | Charts | **Exploratory Analysis** -> try all 5 chart types | Histogram of `customer_age`, bar of `region`, box of `total_amount` by `category`, scatter of `quantity` vs `total_amount`, heatmap |
| 7 | Outliers | **Preprocessing** -> **Detect outliers** | `unit_price` shows 3 outliers |
| 8 | Cleaning | Tick *Remove duplicates*, numeric = median, categorical = mode, outliers = cap, tick `region` and `category` for one-hot, scaling = StandardScaler -> **Apply operations** | Result message list; top-right switch to *Original data* to compare |
| 9 | Reset | **Reset to original** | Processed copy equals the original again |
| 10 | Date features | **Feature Engineering** -> `order_date` is detected -> **Create date features** | `order_date_day/month/year` columns appear |
| 11 | New feature | Column A `quantity`, operation `A x B`, Column B `unit_price` | New column created |
| 12 | Constant / correlated | **Drop constant columns**; **Find pairs** (finds `unit_price` / `unit_price_usd`) then **Drop one column of each pair** | Columns removed |
| 13 | ML | **ML Recommendations** -> target `satisfied` -> **Get recommendations** and **Run quick test** | Classification, 4 algorithms with reasons, accuracy scores. Try `total_amount` for regression |
| 14 | Download | **Download and Export** | Cleaned CSV, cleaned Excel and a text report with real numbers |

## 5. Common errors and solutions

| Problem | Solution |
|---------|----------|
| `python` not found | Try `python3`, or reinstall Python and tick "Add to PATH" |
| `ModuleNotFoundError: No module named 'flask'` | Activate the virtual environment, then `pip install -r requirements.txt` |
| `.xls` file does not open | `pip install xlrd` (already in requirements.txt) |
| Charts stay empty / `Plotly is not defined` | Make sure `plotly` is installed. As a fallback the app loads plotly.js from the internet |
| `Address already in use` (port 5000) | Close the other program or change `port=5000` at the bottom of `app.py` |
| "Please upload a dataset first" | The server restarted (Flask reloads when you edit code). Upload the file again |
| One-hot encoding "too many columns" | Only select categorical columns with few unique values |
| Quick test says "not enough rows" | The dataset needs at least 20 rows with a target value |

## 6. How the application works (for the examiner)

1. **Browser -> Flask.** `script.js` sends requests with `fetch()` to routes in `app.py` (for example `/api/upload`, `/api/profile`).
2. **Reading data.** `file_handler.py` picks the right Pandas function (`read_csv`, `read_excel`, `read_json` ...) and always returns a DataFrame. From here on every module works the same for every file format.
3. **Two copies.** Flask stores `original` (never modified) and `processed` (a copy). All preprocessing and feature engineering change only the processed copy. The "Viewing" switch at the top shows either version.
4. **Profiling.** `profiling.py` computes real values with Pandas: `isna().sum()`, `duplicated()`, `nunique()`, `mean()`, `median()`, `std()` ...
5. **Charts.** `eda.py` builds Plotly figure data from the selected columns; the browser draws it with plotly.js.
6. **Preprocessing.** `preprocessing.py` fills missing values (mean / median / mode), removes duplicates, finds outliers with the IQR rule (values below Q1 - 1.5 x IQR or above Q3 + 1.5 x IQR), one-hot encodes with `pd.get_dummies`, and scales with scikit-learn's `StandardScaler` / `MinMaxScaler`.
7. **Feature engineering.** `feature_engineering.py` converts dates and extracts day / month / year, creates new columns from two columns, and finds constant and highly correlated columns.
8. **ML recommendation.** `ml_recommendation.py` decides the problem type (text target or numeric target with <= 10 whole-number values = classification, otherwise regression), recommends algorithms with reasons based on dataset size and quality, and can run a quick 80/20 train-test experiment to show real accuracy or R2 scores.
9. **Download.** The processed DataFrame is written with `to_csv` / `to_excel`, and a text report is generated from the real statistics.

## 7. Team work division

| Member | Responsibility | Files |
|--------|----------------|-------|
| **Prince Kumar** - Frontend and dashboard | Layout, sidebar, upload section, tables, styling, all JavaScript | `templates/index.html`, `static/css/style.css`, `static/js/script.js` |
| **Aaditaya Bajpai** - Profiling and EDA | Statistics, summary cards, charts | `modules/profiling.py`, `modules/eda.py` |
| **Dhruv Pundhir** - Preprocessing and feature engineering | Cleaning, encoding, scaling, outliers, new features | `modules/preprocessing.py`, `modules/feature_engineering.py` |
| **Vansh Shakya** - Flask backend and ML | README, sample data | `app.py`, `modules/file_handler.py`, `modules/ml_recommendation.py`, `README.md` |

### Combining everyone's work with GitHub

1. **Member 4** creates an empty repo on GitHub, adds the other three as collaborators (Settings -> Collaborators), then pushes this project:
   ```bash
   git init
   git add .
   git commit -m "Initial project: DataFuse AI"
   git branch -M main
   git remote add origin https://github.com/<username>/DataFuse-AI.git
   git push -u origin main
   ```
2. **Members 1-3** clone it: `git clone https://github.com/<username>/DataFuse-AI.git`
3. Each member works on their **own branch** and only edits their own files (this avoids merge conflicts):
   ```bash
   git checkout -b member1-frontend      # member2-profiling-eda, member3-preprocessing, member4-backend-ml
   # ... edit your files ...
   git add .
   git commit -m "Describe what you changed"
   git push -u origin member1-frontend
   ```
4. On GitHub open a **Pull Request** from your branch into `main`; another member reviews and clicks **Merge**.
5. Before starting new work everyone updates their copy:
   ```bash
   git checkout main
   git pull origin main
   git checkout member1-frontend
   git merge main
   ```
6. If two people must edit the same file (usually `app.py`), tell the team first and merge one after the other.
