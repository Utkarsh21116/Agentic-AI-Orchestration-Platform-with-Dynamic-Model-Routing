from pathlib import Path


OUTPUT_DIR = Path(__file__).resolve().parent.parent / "outputs"


def resolve_output_filepath(output_path: str, default_title: str, extension: str) -> Path:
	filename = Path(output_path).name if output_path else default_title
	if not filename:
		filename = "document"

	path = Path(filename)
	if path.suffix.lower() != extension.lower():
		path = path.with_suffix(extension)

	OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
	return OUTPUT_DIR / path.name
