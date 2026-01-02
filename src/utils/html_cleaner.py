"""
HTML cleaning utility - integrates with existing dom_parser and patterns for better context extraction.
"""
from bs4 import BeautifulSoup
from typing import Dict, List
from .dom_parser import SimpleDOMParser
from .patterns import COMPILED_PATTERNS


def extract_html_snippet(html: str, max_length: int = 8000) -> str:
    """
    Extract a clean snippet of HTML for scraper generation prompts.
    Uses SimpleDOMParser to intelligently extract relevant content.
    
    Args:
        html: Raw HTML string
        max_length: Maximum length of snippet
    
    Returns:
        HTML snippet with relevant structure focused on meeting data
    """
    # Use existing SimpleDOMParser for intelligent parsing
    parser = SimpleDOMParser()
    parsed = parser.parse_html(html)
    
    # Get DOM structure (already cleaned - scripts/styles removed)
    soup = BeautifulSoup(html, 'lxml')
    
    # Remove noise
    for tag in soup.find_all(['script', 'style', 'noscript', 'iframe', 'svg', 'meta', 'link']):
        tag.decompose()
    
    cleaned_html = str(soup)
    
    # If still too long, extract key elements
    if len(cleaned_html) > max_length:
        soup = BeautifulSoup(html, 'lxml')
        
        # Remove noise
        for tag in soup.find_all(['script', 'style', 'noscript', 'iframe', 'svg', 'meta', 'link']):
            tag.decompose()
        
        # Focus on content-rich elements
        content_elements = []
        
        # Find tables (common for meeting data)
        tables = soup.find_all('table')
        if tables:
            content_elements.extend(tables[:3])  # First 3 tables
        
        # Find lists
        lists = soup.find_all(['ul', 'ol'])
        if lists:
            content_elements.extend(lists[:3])  # First 3 lists
        
        # Find divs with meeting-related classes using patterns
        meeting_divs = soup.find_all('div', class_=COMPILED_PATTERNS['meeting_container'])
        if meeting_divs:
            content_elements.extend(meeting_divs[:2])
        
        # If we found relevant elements, use them
        if content_elements:
            snippet = '\n\n'.join(str(elem) for elem in content_elements)
        else:
            # Fallback: use main content
            main = soup.find('main') or soup.find('body')
            snippet = str(main) if main else str(soup)
        
        # Truncate if needed
        if len(snippet) > max_length:
            snippet = snippet[:max_length] + "..."
        
        return snippet
    
    return cleaned_html


def get_html_structure_summary(html: str) -> Dict:
    """
    Get a comprehensive summary of HTML structure using SimpleDOMParser.
    
    Returns:
        Dict with structure info (tables, lists, forms, meeting indicators, etc.)
    """
    parser = SimpleDOMParser()
    parsed = parser.parse_html(html)
    soup = BeautifulSoup(html, 'lxml')
    
    # Get DOM structure from SimpleDOMParser
    dom = parsed.get('dom', {})
    
    # Basic counts
    summary = {
        'tables': len(soup.find_all('table')),
        'lists': len(soup.find_all(['ul', 'ol'])),
        'forms': len(soup.find_all('form')),
        'selects': len(soup.find_all('select')),
        'buttons': len(soup.find_all('button')),
        'links': len(soup.find_all('a')),
        'divs_with_meeting_class': len(soup.find_all('div', class_=COMPILED_PATTERNS['meeting_container'])),
        'total_text_length': len(soup.get_text()),
        'has_parsed_dom': dom is not None,  # From SimpleDOMParser
    }
    
    # Add meeting-specific indicators using existing patterns
    text = soup.get_text().lower()
    summary['has_meeting_keywords'] = bool(COMPILED_PATTERNS['meeting_keywords'].search(text))
    
    # Check for date patterns using existing patterns
    summary['date_patterns_found'] = len(COMPILED_PATTERNS['date_patterns'].findall(text))
    
    return summary


def get_meeting_focused_context(html: str, max_length: int = 10000) -> Dict:
    """
    Get context specifically focused on meeting data extraction.
    Combines SimpleDOMParser intelligence with targeted extraction.
    
    Returns:
        Dict with:
        - snippet: Cleaned HTML snippet
        - structure: Structure summary
        - suggestions: Suggested container selectors
    """
    soup = BeautifulSoup(html, 'lxml')
    
    # Get structure summary
    structure = get_html_structure_summary(html)
    
    # Get HTML snippet
    snippet = extract_html_snippet(html, max_length)
    
    # Suggest potential container selectors based on structure
    suggestions = []
    
    if structure['tables'] > 0:
        # Find tables with meeting-like content using patterns
        for table in soup.find_all('table')[:3]:
            table_text = table.get_text().lower()
            if COMPILED_PATTERNS['meeting_keywords'].search(table_text):
                classes = ' '.join(table.get('class', []))
                if classes:
                    suggestions.append(f"table.{classes.replace(' ', '.')}")
                else:
                    suggestions.append("table")
    
    if structure['lists'] > 0:
        for ul in soup.find_all(['ul', 'ol'])[:2]:
            ul_text = ul.get_text().lower()
            if COMPILED_PATTERNS['meeting_keywords'].search(ul_text):
                classes = ' '.join(ul.get('class', []))
                if classes:
                    suggestions.append(f"{ul.name}.{classes.replace(' ', '.')}")
    
    return {
        'snippet': snippet,
        'structure': structure,
        'suggested_containers': suggestions[:5]  # Top 5 suggestions
    }

