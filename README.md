# Zippto Night Owl

Are late-night orders making or losing money? Night (00-04 IST) margin is -Rs 21.52 per order; day is +Rs 97.17.

- `sql/01_clean.sql`, `sql/02_questions.sql`: cleaning and the 12 queries (answers in `ANSWERS.md`)
- `build.py`: experiment, bonus analyses, `report.pdf` and dashboard data
- `app.py`: Streamlit dashboard

## Run
    pip install -r requirements.txt -r requirements-build.txt
    python build.py path/to/dataset
    streamlit run app.py

To run the 12 queries, execute `sql/01_clean.sql` then `sql/02_questions.sql` in DuckDB from the dataset folder.
