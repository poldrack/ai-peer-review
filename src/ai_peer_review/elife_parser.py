import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Tuple
from urllib.parse import urlparse

import requests


def download_elife_xml(url: str, base_dir: str = "elife") -> Tuple[str, str]:
    """
    Download an XML file from a GitHub repository and parse it to extract
    article text and peer reviews.
    
    Args:
        url: GitHub URL to the XML file (e.g., https://github.com/elifesciences/elife-article-xml/blob/master/preprints/elife-preprint-100280-v1.xml)
        base_dir: Base directory to save files (default: "elife")
    
    Returns:
        Tuple of (article_file_path, reviews_file_path)
    """
    # Convert GitHub blob URL to raw URL
    raw_url = _convert_github_url_to_raw(url)
    
    # Extract filename from URL
    filename = Path(urlparse(url).path).name
    article_name = filename.replace('.xml', '')
    
    # Create directory structure
    output_dir = Path(base_dir) / article_name
    output_dir.mkdir(parents=True, exist_ok=True)
    
    # Download XML file
    response = requests.get(raw_url)
    response.raise_for_status()
    
    # Parse XML and extract content
    article_text, peer_reviews = _parse_elife_xml(response.text)
    
    # Save files
    article_file = output_dir / "article.txt"
    reviews_file = output_dir / "peer_reviews.txt"
    
    with open(article_file, 'w', encoding='utf-8') as f:
        f.write(article_text)
    
    with open(reviews_file, 'w', encoding='utf-8') as f:
        f.write(peer_reviews)
    
    return str(article_file), str(reviews_file)


def _convert_github_url_to_raw(url: str) -> str:
    """Convert GitHub blob URL to raw URL for direct download."""
    if 'github.com' in url and '/blob/' in url:
        return url.replace('github.com', 'raw.githubusercontent.com').replace('/blob/', '/')
    return url


def _parse_elife_xml(xml_content: str) -> Tuple[str, str]:
    """
    Parse eLife XML content to extract article text and peer reviews.
    
    Args:
        xml_content: Raw XML content as string
    
    Returns:
        Tuple of (article_text, peer_reviews_text)
    """
    root = ET.fromstring(xml_content)
    
    # Extract article text
    article_parts = []
    
    # Add title
    title_elem = root.find('.//article-title')
    if title_elem is not None:
        article_parts.append(f"Title: {_get_text_content(title_elem)}\n")
    
    # Add abstract
    abstract_elem = root.find('.//abstract')
    if abstract_elem is not None:
        article_parts.append(f"Abstract:\n{_get_text_content(abstract_elem)}\n")
    
    # Add main body sections
    body_elem = root.find('.//body')
    if body_elem is not None:
        for sec in body_elem.findall('.//sec'):
            sec_title = sec.find('.//title')
            if sec_title is not None:
                article_parts.append(f"\n{_get_text_content(sec_title)}\n")
            
            # Get section content (excluding nested sections)
            for p in sec.findall('./p'):
                article_parts.append(f"{_get_text_content(p)}\n")
    
    # Extract peer reviews
    review_parts = []
    
    # Look for review elements (eLife typically uses sub-article for reviews)
    for sub_article in root.findall('.//sub-article[@article-type="referee-report"]'):
        review_title = sub_article.find('.//article-title')
        if review_title is not None:
            review_parts.append(f"{_get_text_content(review_title)}\n")
        
        review_body = sub_article.find('.//body')
        if review_body is not None:
            # First check for sections
            sections = review_body.findall('.//sec')
            if sections:
                for sec in sections:
                    sec_title = sec.find('.//title')
                    if sec_title is not None:
                        review_parts.append(f"\n{_get_text_content(sec_title)}\n")
                    
                    for p in sec.findall('./p'):
                        review_parts.append(f"{_get_text_content(p)}\n")
            else:
                # If no sections, look for paragraphs directly under body
                for p in review_body.findall('./p'):
                    review_parts.append(f"{_get_text_content(p)}\n")
        
        review_parts.append("\n" + "="*50 + "\n")  # Separator between reviews
    
    # Also look for review-related content in other locations
    for review_elem in root.findall('.//review'):
        review_parts.append(f"{_get_text_content(review_elem)}\n")
        review_parts.append("\n" + "="*50 + "\n")
    
    article_text = ''.join(article_parts).strip()
    peer_reviews_text = ''.join(review_parts).strip()
    
    if not peer_reviews_text:
        peer_reviews_text = "No peer reviews found in this XML file."
    
    return article_text, peer_reviews_text


def _get_text_content(element) -> str:
    """Recursively extract text content from XML element, preserving structure."""
    if element is None:
        return ""
    
    text_parts = []
    
    # Add element's direct text
    if element.text:
        text_parts.append(element.text.strip())
    
    # Process child elements
    for child in element:
        child_text = _get_text_content(child)
        if child_text:
            text_parts.append(child_text)
        
        # Add tail text after child element
        if child.tail:
            text_parts.append(child.tail.strip())
    
    return ' '.join(filter(None, text_parts))