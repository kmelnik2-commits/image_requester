# CLI Image Requester

A CLI tool to generate a 3x3 Product Catalog from a single product image using the [BRIA AI](https://bria.ai) reimagine API.

## Concept

The tool takes a local image or a URL of a product, uses BRIA's generative AI to "reimagine" it in different environments (Kitchen, Outdoor, Studio), and arranges the results into a grid catalog.

Key features:
-   **Automated Background Generation**: Places your product in professional settings.
-   **Concurrent Processing**: Uses `asyncio` and `aiohttp` for fast, parallel API requests.
-   **Flexible Output**: Generates individual composite images and a final catalog in PDF or PNG format.
-   **Customizable**: Configurable canvas sizes and grid layouts (via code).

## Architecture

The project is structured as a Python package.

### `image_requester/`
-   **`core.py`**: Contains the `ImageManager` class, which handles the core logic:
    -   Image loading and resizing.
    -   Composite creation (placing product associated with a prompt).
    -   Async API communication with BRIA.
    -   Grid generation and PDF/PNG saving.
-   **`main.py`**: The entry point for the CLI. Handles argument parsing using `argparse`.

### `setup.py`
-   Defines the package metadata and dependencies (`aiohttp`, `Pillow`).
-   Specifies the console script entry point `image-requester`.

## Installation

### Prerequisites
-   Python 3.8+
-   BRIA API Key

### Building the Wheel

To build a distributable `.whl` file, run:

```bash
python3 setup.py sdist bdist_wheel
```

This will create a `dist/` directory containing the `.whl` file (e.g., `image_requester-0.1.0-py3-none-any.whl`).

### Installing the Wheel

You can install the built wheel using `pip`:

```bash
pip install dist/image_requester-0.1.0-py3-none-any.whl
```

Or install directly from source in editable mode for development:

```bash
pip install -e .
```

## Usage

Once installed, the `image-requester` command is available.

```bash
image-requester --image-url <PATH_OR_URL> [OPTIONS]
```

### Arguments

-   `-i`, `--image-url` (Required): Local path or URL to the input product image.
-   `-k`, `--api-key`: BRIA API Key. Alternatively, set `BRIA_API_KEY` env var.
-   `-o`, `--output-dir`: Output directory (default: `output`).
-   `-f`, `--catalog-format`: Output format: `pdf` (default) or `png`.
-   `-v`, `--verbose`: Enable verbose output.
-   `--no-verify-ssl`: Disable SSL verification (useful for some corporate networks).

### Examples

**Minimal usage (using env var for API key):**
```bash
export BRIA_API_KEY=your_key_here
image-requester -i product.jpg
```

**Full usage:**
```bash
image-requester \
  -i https://example.com/shoe.png \
  -k your_api_key \
  -o my_catalog \
  -f png \
  -v
```

## Development

To run the code without installing:

```bash
python3 -m image_requester.main --help
```
