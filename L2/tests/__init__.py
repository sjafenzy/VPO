from pathlib import Path


def load_tests(loader, standard_tests, pattern):
    """Discover the laboratory test modules when running `manage.py test L2.tests`."""
    package_dir = Path(__file__).resolve().parent
    project_root = package_dir.parents[1]
    return loader.discover(
        start_dir=str(package_dir),
        pattern=pattern or "test*.py",
        top_level_dir=str(project_root),
    )
