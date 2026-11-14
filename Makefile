.PHONY: all app test clean
all:  ; python run_pipeline.py
app:  ; streamlit run app/dashboard.py
test: ; python tests/test_project.py && python tests/smoke_streamlit.py
