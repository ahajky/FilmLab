"""Command line entry points."""

import argparse

from filmlab import __version__


def main() -> None:
    parser = argparse.ArgumentParser(prog="filmlab", description="FilmLab：直方图规定化复古滤镜。")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command")
    e01 = commands.add_parser("e01", help="运行 E01 合成灰度数值实验")
    e01.add_argument("--config", required=True, help="实验配置 JSON")
    e01.add_argument("--output", required=True, help="新建输出目录；禁止覆盖")
    e02 = commands.add_parser("e02", help="RGB 图片分通道规定化与强度对照")
    e02.add_argument("--input", required=True)
    e02.add_argument("--reference", required=True)
    e02.add_argument("--output", required=True)
    e02.add_argument("--provenance", required=True, help="输入与参考图来源 JSON")
    e02.add_argument("--alphas", nargs="+", type=float, default=[0, .25, .5, .75, 1])
    e02.add_argument("--mode", choices=["rgb", "monochrome"], default="rgb")
    e02.add_argument("--exclude-reference", nargs=4, type=float, action="append", default=[], metavar=("LEFT","TOP","RIGHT","BOTTOM"))
    e02.add_argument("--max-edge", type=int, default=800)
    web = commands.add_parser("serve", help="启动本地滤镜网页")
    web.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if args.command == "e01":
        from filmlab.e01 import run
        try:
            output = run(args.config, args.output)
        except (ValueError, OSError, KeyError, TypeError) as error:
            parser.exit(2, f"E01 failed: {error}\n")
        print(f"E01 saved: {output}")
    elif args.command == "e02":
        try:
            from filmlab.e02 import run
            output = run(args.input, args.reference, args.output, args.provenance, args.alphas, args.max_edge, args.mode, args.exclude_reference)
        except (ValueError, OSError, KeyError, TypeError, ImportError) as error:
            parser.exit(2, f"E02 failed: {error}\n")
        print(f"E02 saved: {output}")
    elif args.command == "serve":
        from filmlab.web import serve
        serve(args.port)
    else:
        parser.print_help()
