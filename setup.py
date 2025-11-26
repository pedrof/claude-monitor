from setuptools import setup, find_packages

setup(
    name="claude-monitor",
    version="1.0.0",
    description="Monitor Claude API usage and automatically switch between Anthropic and AWS Bedrock",
    author="Claude Monitor Team",
    package_dir={"": "src"},
    packages=find_packages(where="src"),
    install_requires=[
        "pyyaml>=6.0",
        "requests>=2.31.0",
        "python-daemon>=3.0.0",
        "lockfile>=0.12.2",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.0",
            "pytest-cov>=4.1.0",
        ]
    },
    entry_points={
        "console_scripts": [
            "claude-monitor=claude_monitor.cli:main",
        ],
    },
    python_requires=">=3.8",
)
