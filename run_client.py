# -*- coding: utf-8 -*-
"""客户端启动入口：py run_client.py [--host 127.0.0.1] [--port 9527]"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from client.ui import GomokuApp


def main(argv=None):
    parser = argparse.ArgumentParser(description="五子棋网络客户端")
    parser.add_argument("--host", default=None,
                        help="服务器地址；不填则使用上次保存的地址")
    parser.add_argument("--port", type=int, default=None,
                        help="服务器端口；不填则使用上次保存的端口")
    args = parser.parse_args(argv)
    app = GomokuApp(options={"host": args.host, "port": args.port})
    app.mainloop()


if __name__ == "__main__":
    main()
