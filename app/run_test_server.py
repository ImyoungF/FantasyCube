# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from server import app
app.run(host="127.0.0.1", port=8082, debug=False)