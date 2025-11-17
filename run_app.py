import os
os.environ['TOKENIZERS_PARALLELISM'] = 'false'
os.environ['OMP_NUM_THREADS'] = '1'
os.environ['MKL_NUM_THREADS'] = '1'

if __name__ == '__main__':
    import streamlit.web.cli as stcli
    import sys
    sys.argv = ["streamlit", "run", "app.py"]
    sys.exit(stcli.main())
