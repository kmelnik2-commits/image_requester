import os
import io
import aiohttp
import asyncio
import base64
from typing import Optional, Tuple, List
from PIL import Image

BRIA_ENDPOINT = "https://engine.prod.bria-api.com/v1/reimagine"

DEFAULT_ENVIRONMENTS = {
    "kitchen": "Professional product photography in a modern kitchen, blurry background, high quality, 4k",
    "outdoor": "Product photography on a wooden table in a sunny outdoor patio, nature background, bright natural lighting",
    "studio": "Clean studio shot, minimal grey backdrop, soft studio lighting, high resolution",
}


class ImageManager:
    """
    Manages the image generation process.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        output_dir: str = "output",
        verbose: bool = False,
        verify_ssl: bool = True,
        environments: Optional[dict] = None,
    ):
        """
        Initializes the ImageManager with the given parameters.

        Args:
            api_key (Optional[str]): BRIA API key. If not provided, checks BRIA_API_KEY environment variable.
            output_dir (str): Directory to save the generated images and catalog. Default is 'output'.
            verbose (bool): Enable verbose debug output.
            verify_ssl (bool): Enable SSL certificate verification.
            environments (Optional[dict]): Dictionary of custom environments (name -> prompt).
        """
        self._api_key = None
        self.api_key = api_key or os.getenv("BRIA_API_KEY")
        if not self.api_key:
            raise ValueError("BRIA API key is required.")
        self.output_dir = output_dir
        self.verbose = verbose
        self.verify_ssl = verify_ssl
        self.environments = environments or DEFAULT_ENVIRONMENTS

        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def create_composite(
        self,
        product: Image.Image,
        position: str,
        canvas_size: Tuple[int, int] = (1024, 1024),
        max_dim: int = 600,
        margin: int = 100,
    ) -> io.BytesIO:
        """
        Creates a composite image with the product positioned on a canvas.
        Takes a PIL Image object directly.

        Args:
            product (Image.Image): The product image to be positioned on the canvas.
            position (str): The position of the product on the canvas. Must be one of 'left', 'center', or 'right'.
            canvas_size (Tuple[int, int]): The size of the canvas. Default is (1024, 1024).
            max_dim (int): The maximum dimension of the product image. Default is 600.
            margin (int): The margin between the product and the edges of the canvas. Default is 100.

        Returns:
            io.BytesIO: The composite image.
        """
        canvas = Image.new("RGB", canvas_size, (255, 255, 255))  # White background for Canny

        # Resize product
        ratio = min(max_dim / product.width, max_dim / product.height)
        new_size = (int(product.width * ratio), int(product.height * ratio))
        product_resized = product.resize(new_size, Image.Resampling.LANCZOS)

        # Calculate coordinates
        x_offset = 0
        y_offset = (canvas_size[1] - product_resized.height) // 2

        if position == "left":
            x_offset = margin
        elif position == "center":
            x_offset = (canvas_size[0] - product_resized.width) // 2
        elif position == "right":
            x_offset = canvas_size[0] - product_resized.width - margin

        canvas.paste(product_resized, (x_offset, y_offset), product_resized)

        output = io.BytesIO()
        canvas.save(output, format="PNG")
        output.seek(0)
        return output

    async def generate_image(
        self, session: aiohttp.ClientSession, prompt: str, image_data: io.BytesIO, env: str, pos: str
    ) -> Tuple[str, str, List[bytes]]:
        """
        Calls BRIA API to generate an image using the reimagine endpoint.
        Returns (environment, position, list_of_image_bytes).

        Args:
            session (aiohttp.ClientSession): The aiohttp session to use for the request.
            prompt (str): The prompt to use for the request.
            image_data (io.BytesIO): The image data to use for the request.
            env (str): The environment to use for the request.
            pos (str): The position to use for the request.

        Returns:
            Tuple[str, str, List[bytes]]: The environment, position, and list of image bytes.
        """
        headers = {"api_token": self.api_key, "Content-Type": "application/json"}

        # Convert image_data to base64
        image_data.seek(0)
        base64_str = base64.b64encode(image_data.getvalue()).decode("utf-8")

        payload = {
            "prompt": prompt,
            "structure_image_file": base64_str,
            "num_results": 3,
            "sync": True,
            "fast": True,
        }
        try:
            async with session.post(BRIA_ENDPOINT, headers=headers, json=payload) as response:
                if response.status != 200:
                    text = await response.text()
                    raise ValueError(f"API Error ({response.status}): {text}")

                result = await response.json()

                if "result" in result and len(result["result"]) > 0:
                    downloaded_images = []

                    for i, item in enumerate(result["result"]):
                        if "urls" in item and len(item["urls"]) > 0:
                            image_url = item["urls"][0]
                            async with session.get(image_url) as img_resp:
                                if img_resp.status != 200:
                                    print(f"Warning: Failed to download image {i} from {image_url}: {img_resp.status}")
                                    continue
                                content = await img_resp.read()
                                downloaded_images.append(content)

                    if not downloaded_images:
                        raise ValueError("Failed to download any images.")

                    return (env, pos, downloaded_images)
                else:
                    raise ValueError(f"API result format unexpected: {result}")

        except Exception as e:
            raise ValueError(f"Request failed for {env}-{pos}: {e}")

    async def _load_input_image(self, session: aiohttp.ClientSession, image_url: str) -> Image.Image:
        """Loads the input image from URL or local path.

        Args:
            session (aiohttp.ClientSession): The aiohttp session to use for the request.
            image_url (str): The URL or path to the input image.

        Returns:
            Image.Image: The loaded image.
        """
        try:
            if image_url.startswith("http://") or image_url.startswith("https://"):
                if self.verbose:
                    print(f"  Downloading image from {image_url}...")
                async with session.get(image_url) as resp:
                    if resp.status != 200:
                        raise ValueError(f"Failed to download input image: {resp.status}")
                    img_bytes = await resp.read()
                    return Image.open(io.BytesIO(img_bytes)).convert("RGBA")
            else:
                if not os.path.exists(image_url):
                    raise FileNotFoundError(f"Image path '{image_url}' not found.")
                return Image.open(image_url).convert("RGBA")
        except Exception as e:
            raise ValueError(f"Failed to load input image: {e}")

    def _prepare_composites(self, product_img: Image.Image) -> List[Tuple[str, str, str, io.BytesIO]]:
        """Prepares composite images for all environment and position combinations.

        Args:
            product_img (Image.Image): The product image to prepare composites for.

        Returns:
            List[Tuple[str, str, str, io.BytesIO]]: The list of composites.
        """
        composites = []
        for environment, prompt_base in self.environments.items():
            try:
                comp_bytes = self.create_composite(product_img, "")
                composites.append((environment, "", prompt_base, comp_bytes))
                if self.verbose:
                    print(f"  Prepared composite: {environment}")
            except Exception as e:
                print(f"Error creating composite for {environment}: {e}")
        return composites

    async def _generate_and_save_images(
        self, session: aiohttp.ClientSession, composites: List[Tuple[str, str, str, io.BytesIO]]
    ) -> List[str]:
        """Generates images concurrently and saves them to disk.

        Args:
            session (aiohttp.ClientSession): The aiohttp session to use for the request.
            composites (List[Tuple[str, str, str, io.BytesIO]]): The list of composites to generate images for.

        Returns:
            List[str]: The list of generated image paths.
        """
        tasks = []
        for env, pos, prompt, comp_bytes in composites:
            tasks.append(self.generate_image(session, prompt, comp_bytes, env, pos))

        print(f"  Sending {len(tasks)} requests concurrently...")
        results = await asyncio.gather(*tasks, return_exceptions=True)

        generated_images = []
        for res in results:
            if isinstance(res, Exception):
                print(f"    Task failed: {res}")
            else:
                env, pos, list_img_bytes = res
                for i, img_bytes in enumerate(list_img_bytes):
                    suffix = f"_{i+1}" if len(list_img_bytes) > 1 else ""
                    if pos:
                        filename = f"{env}_{pos}{suffix}.png"
                    else:
                        filename = f"{env}{suffix}.png"

                    filepath = os.path.join(self.output_dir, filename)
                    with open(filepath, "wb") as f:
                        f.write(img_bytes)
                    generated_images.append(filepath)
                    if self.verbose:
                        print(f"    Saved {filepath}")
        return generated_images

    def _create_grid_page(
        self,
        images_paths: List[str],
        page_size: Tuple[int, int] = (2480, 3508),
        grid_dims: Tuple[int, int] = (3, 3),
        margin: int = 100,
    ) -> Image.Image:
        """Creates a grid cover page from the provided images.

        Args:
            images_paths (List[str]): The list of image paths to include in the grid.
            page_size (Tuple[int, int]): The size of the page (width, height). Default is A4 at 300 DPI (2480, 3508).
            grid_dims (Tuple[int, int]): The dimensions of the grid (cols, rows). Default is (3, 3).
            margin (int): The margin around the grid. Default is 100.

        Returns:
            Image.Image: The created grid page.
        """
        page_width, page_height = page_size
        page = Image.new("RGB", page_size, (255, 255, 255))

        # Grid settings
        cols, rows = grid_dims
        grid_width = page_width - (2 * margin)
        # Assume square images, so cell height = cell width
        cell_size = grid_width // cols
        grid_height = cell_size * rows

        start_x = margin
        # Center vertically
        start_y = (page_height - grid_height) // 2

        # Take first (cols * rows) images
        grid_images = images_paths[: cols * rows]

        for i, img_path in enumerate(grid_images):
            try:
                img = Image.open(img_path).convert("RGB")
                img_resized = img.resize((cell_size, cell_size), Image.Resampling.LANCZOS)

                col = i % cols
                row = i // cols

                x = start_x + (col * cell_size)
                y = start_y + (row * cell_size)

                page.paste(img_resized, (x, y))
            except Exception as e:
                print(f"Error adding image {img_path} to grid: {e}")

        return page

    def _save_catalog(self, generated_images: List[str], format: str = "pdf"):
        """Generates and saves a catalog from the generated images.

        Args:
            generated_images (List[str]): The list of generated image paths.
            format (str): The format of the catalog ('pdf' or 'png'). Default is 'pdf'.
        """
        if not generated_images:
            return

        print(f"Generating {format.upper()} catalog...")

        images_data = []

        if len(generated_images) > 0:
            cover_page = self._create_grid_page(generated_images)
            images_data.append(cover_page)

        if not images_data:
            return

        if format.lower() == "pdf":
            pdf_path = os.path.join(self.output_dir, "catalog.pdf")
            images_data[0].save(pdf_path, "PDF", resolution=100.0, save_all=True, append_images=images_data[1:])
            print(f"Catalog saved to {pdf_path}")
        elif format.lower() == "png":
            png_path = os.path.join(self.output_dir, "catalog.png")
            images_data[0].save(png_path, "PNG")
            print(f"Catalog saved to {png_path}")
        else:
            print(f"Unsupported catalog format: {format}")

    async def process(self, image_url: str, catalog_format: str = "pdf"):
        """
        Orchestrates the generation of the product catalog asynchronously.

        Args:
            image_url (str): link which points to the image (or local path)
            catalog_format (str): The format of the catalog ('pdf' or 'png').
        """
        print(f"Starting async generation for: {image_url}")

        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=self.verify_ssl)) as session:
            # 1. Get the Image
            product_img = await self._load_input_image(session, image_url)

            # 2. Prepare composites
            composites = self._prepare_composites(product_img)

            # 3. Generate Images
            generated_images = await self._generate_and_save_images(session, composites)

        # 4. Generate Catalog
        self._save_catalog(generated_images, format=catalog_format)
