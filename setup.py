from setuptools import setup, find_packages

setup(
    name="a_stock_data_toolkit",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "pandas>=1.3.0",
        "numpy>=1.20.0",
        "requests>=2.25.0",
        "pyarrow>=6.0.0",
    ],
)