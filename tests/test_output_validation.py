import json
import os
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional

try:
    import pytest
    HAS_PYTEST = True
except ImportError:
    HAS_PYTEST = False


def find_output_json_files(base_path: str = None) -> List[Path]:
    """Find all output.json files in the project."""
    if base_path is None:
        base_path = Path(__file__).parent.parent
    
    output_files = []
    for root, dirs, files in os.walk(base_path):
        if 'output.json' in files:
            output_files.append(Path(root) / 'output.json')
    
    return output_files


def get_output_file_path() -> Optional[Path]:
    """Get output.json file path from command line args, environment variable, or context vars."""
    if len(sys.argv) > 1:
        file_path = Path(sys.argv[1])
        if file_path.exists():
            return file_path.resolve()
        else:
            print(f"Error: File not found: {file_path}")
            return None
    
    env_path = os.getenv("OUTPUT_JSON_PATH")
    if env_path:
        file_path = Path(env_path)
        if file_path.exists():
            return file_path.resolve()
        else:
            print(f"Error: File not found: {env_path}")
            return None
    
    context_vars_str = os.getenv("CONTEXT_VARS")
    if context_vars_str:
        try:
            context_vars = json.loads(context_vars_str)
            if "output_json_path" in context_vars:
                file_path = Path(context_vars["output_json_path"])
                if file_path.exists():
                    return file_path.resolve()
                else:
                    print(f"Error: File not found: {file_path}")
                    return None
        except (json.JSONDecodeError, KeyError):
            pass
    
    files = find_output_json_files()
    if files:
        return files[0]
    
    return None


def is_valid_url(url: str) -> bool:
    """Check if URL is valid."""
    if not isinstance(url, str) or not url.strip():
        return False
    if url.startswith("javascript:") or url == "#":
        return False
    return url.startswith("http://") or url.startswith("https://")


def validate_structure_and_urls(data: List[Dict[str, Any]]) -> tuple[bool, List[str]]:
    """Validate structure and URLs."""
    errors = []
    
    if not isinstance(data, list):
        errors.append("Output must be a JSON array")
        return False, errors
    
    if len(data) == 0:
        errors.append("Output array is empty")
        return False, errors
    
    for idx, item in enumerate(data):
        if not isinstance(item, dict):
            errors.append(f"Item {idx} is not an object")
            continue
        
        if "source_url" not in item:
            errors.append(f"Item {idx} missing 'source_url'")
        elif not isinstance(item["source_url"], str) or not item["source_url"]:
            errors.append(f"Item {idx} has invalid 'source_url'")
        
        if "meeting_date" not in item:
            errors.append(f"Item {idx} missing 'meeting_date'")
        elif not isinstance(item["meeting_date"], str):
            errors.append(f"Item {idx} 'meeting_date' must be a string")
        
        if "documents" not in item:
            errors.append(f"Item {idx} missing 'documents'")
        elif not isinstance(item["documents"], list):
            errors.append(f"Item {idx} 'documents' must be an array")
        else:
            seen_urls = set()
            for doc_idx, doc in enumerate(item["documents"]):
                if not isinstance(doc, dict):
                    errors.append(f"Item {idx}, document {doc_idx} is not an object")
                    continue
                
                if "url" not in doc:
                    errors.append(f"Item {idx}, document {doc_idx} missing 'url'")
                elif not is_valid_url(doc["url"]):
                    errors.append(f"Item {idx}, document {doc_idx} has invalid URL: '{doc['url']}'")
                else:
                    url_normalized = doc["url"].rstrip("/").lower()
                    if url_normalized in seen_urls:
                        errors.append(f"Item {idx}, document {doc_idx} has duplicate URL: '{doc['url']}'")
                    seen_urls.add(url_normalized)
    
    return len(errors) == 0, errors


def deduplicate_documents(data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Remove duplicate documents within each item based on URL."""
    deduplicated = []
    for item in data:
        if "documents" not in item or not isinstance(item["documents"], list):
            deduplicated.append(item)
            continue
        
        seen_urls = set()
        unique_docs = []
        for doc in item["documents"]:
            if not isinstance(doc, dict) or "url" not in doc:
                continue
            url_normalized = doc["url"].rstrip("/").lower()
            if url_normalized not in seen_urls:
                seen_urls.add(url_normalized)
                unique_docs.append(doc)
        
        item_copy = item.copy()
        item_copy["documents"] = unique_docs
        deduplicated.append(item_copy)
    
    return deduplicated


def print_sample_items(data: List[Dict[str, Any]], count: int = 3) -> None:
    """Print sample items from the output."""
    print(f"\n{'='*60}")
    print(f"Sample Items (showing {min(count, len(data))} of {len(data)}):")
    print(f"{'='*60}")
    
    for idx, item in enumerate(data[:count]):
        print(f"\n[Item {idx + 1}]")
        print(f"  source_url: {item.get('source_url', 'N/A')}")
        print(f"  meeting_date: {item.get('meeting_date', 'N/A')}")
        print(f"  documents: {len(item.get('documents', []))} document(s)")
        for doc_idx, doc in enumerate(item.get('documents', [])[:2]):
            print(f"    - [{doc.get('type', 'N/A')}] {doc.get('url', 'N/A')[:80]}...")


if HAS_PYTEST:
    @pytest.fixture
    def output_file_path():
        """Fixture to get output.json file path."""
        file_path = get_output_file_path()
        if not file_path:
            pytest.skip("No output.json file found or specified")
        return file_path

    def test_output_json_exists(output_file_path):
        """Test that output.json file exists."""
        assert output_file_path.exists(), f"output.json not found at {output_file_path}"

    def test_output_json_valid_json(output_file_path):
        """Test that output.json is valid JSON."""
        with open(output_file_path, 'r', encoding='utf-8') as f:
            try:
                data = json.load(f)
                assert data is not None, "JSON file is empty or null"
            except json.JSONDecodeError as e:
                pytest.fail(f"Invalid JSON: {e}")

    def test_output_json_structure(output_file_path):
        """Test that output.json has correct structure and valid URLs."""
        with open(output_file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        is_valid, errors = validate_structure_and_urls(data)
        
        if errors:
            error_msg = "\n".join(f"  - {err}" for err in errors)
            pytest.fail(f"Validation failed:\n{error_msg}")

    def test_output_json_item_count(output_file_path):
        """Test and print item count."""
        with open(output_file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        item_count = len(data)
        print(f"\n{'='*60}")
        print(f"Total Items: {item_count}")
        print(f"{'='*60}")
        
        assert item_count > 0, "Output must contain at least one item"
        
        print_sample_items(data, count=3)


if __name__ == "__main__":
    test_file = get_output_file_path()
    if not test_file:
        print("Error: No output.json file found or specified")
        print("\nUsage:")
        print("  python3 tests/test_output_validation.py <path_to_output.json>")
        print("  OUTPUT_JSON_PATH=<path> python3 tests/test_output_validation.py")
        print("\nExample:")
        print("  python3 tests/test_output_validation.py output/domains/irvingtx_gov/output.json")
        sys.exit(1)
    
    print(f"Testing: {test_file}")
    
    with open(test_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    original_doc_count = sum(len(item.get("documents", [])) for item in data)
    data = deduplicate_documents(data)
    deduplicated_doc_count = sum(len(item.get("documents", [])) for item in data)
    
    if original_doc_count != deduplicated_doc_count:
        print(f"\n⚠️  Removed {original_doc_count - deduplicated_doc_count} duplicate documents")
        with open(test_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        print(f"✅ Updated file with deduplicated documents")
    
    is_valid, errors = validate_structure_and_urls(data)
    if not is_valid:
        print("\n❌ Validation errors:")
        for err in errors:
            print(f"  - {err}")
        sys.exit(1)
    
    print(f"\n✅ Valid structure")
    print(f"✅ Valid URLs")
    print(f"✅ No duplicates")
    print(f"✅ Total items: {len(data)}")
    print(f"EXTRACTED_COUNT: {len(data)}")
    
    print_sample_items(data, count=3)
    
    print(f"\n✅ All validation checks passed!")
    print(f"⚠️  IMPORTANT: Verify extracted count ({len(data)}) matches total items on page")
