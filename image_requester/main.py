import argparse
import sys
import asyncio
import json
import os
from .core import ImageManager


def parse_args():
    parser = argparse.ArgumentParser(
        description="Generate a 3x3 Product Catalog from a Single Product Image using BRIA."
    )
    parser.add_argument(
        "--image-url",
        "-i",
        required=True,
        help="URL or path to the input product image.",
    )
    parser.add_argument(
        "--api-key",
        "-k",
        help="BRIA API Key. If not provided, checks BRIA_API_KEY environment variable.",
    )
    parser.add_argument(
        "--output-dir",
        "-o",
        default="output",
        help="Directory to save the generated images and catalog. Default is 'output'.",
    )
    parser.add_argument(
        "--verbose",
        "-v",
        action="store_true",
        help="Enable verbose debug output.",
    )
    parser.add_argument(
        "--no-verify-ssl",
        action="store_true",
        help="Disable SSL certificate verification.",
    )
    parser.add_argument(
        "--catalog-format",
        "-f",
        default="pdf",
        choices=["pdf", "png"],
        help="Format of the output catalog. Choices: 'pdf', 'png'. Default is 'pdf'.",
    )
    parser.add_argument(
        "--environments",
        "-e",
        help="Path to a JSON file containing custom environments (name -> prompt).",
    )
    return parser.parse_args()


def main():
    args = parse_args()

    custom_environments = None
    if args.environments:
        try:
            with open(args.environments, "r") as f:
                custom_environments = json.load(f)
        except Exception as e:
            print(f"Error loading environments from {args.environments}: {e}", file=sys.stderr)
            sys.exit(1)

    try:
        manager = ImageManager(
            args.api_key,
            args.output_dir,
            args.verbose,
            verify_ssl=not args.no_verify_ssl,
            environments=custom_environments,
        )
        asyncio.run(manager.process(args.image_url, catalog_format=args.catalog_format))
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


def entry_point():
    main()


if __name__ == "__main__":
    main()
