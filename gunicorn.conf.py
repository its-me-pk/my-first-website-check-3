import os

port = int(os.environ.get("PORT", 5001))
bind = f"0.0.0.0:{port}"
workers = 4
threads = 8
timeout = 120
keepalive = 5
worker_class = "gthread"
accesslog = "-"
errorlog = "-"
