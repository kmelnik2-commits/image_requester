from setuptools import setup, find_packages

setup(
    name="image-requester",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "aiohttp",
        "Pillow",
    ],
    entry_points={
        "console_scripts": [
            "image-requester=image_requester.main:entry_point",
        ],
    },
)
