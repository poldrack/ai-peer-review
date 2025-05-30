import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests

from ai_peer_review.elife_parser import (
    _convert_github_url_to_raw,
    _get_text_content,
    _parse_elife_xml,
    download_elife_xml,
)


class TestConvertGithubUrl:
    def test_convert_blob_url_to_raw(self):
        blob_url = "https://github.com/elifesciences/elife-article-xml/blob/master/preprints/elife-preprint-100280-v1.xml"
        expected = "https://raw.githubusercontent.com/elifesciences/elife-article-xml/master/preprints/elife-preprint-100280-v1.xml"
        assert _convert_github_url_to_raw(blob_url) == expected
    
    def test_non_github_url_unchanged(self):
        url = "https://example.com/file.xml"
        assert _convert_github_url_to_raw(url) == url
    
    def test_raw_url_unchanged(self):
        raw_url = "https://raw.githubusercontent.com/user/repo/branch/file.xml"
        assert _convert_github_url_to_raw(raw_url) == raw_url


class TestGetTextContent:
    def test_simple_text_element(self):
        import xml.etree.ElementTree as ET
        element = ET.fromstring("<p>Hello world</p>")
        assert _get_text_content(element) == "Hello world"
    
    def test_element_with_children(self):
        import xml.etree.ElementTree as ET
        element = ET.fromstring("<p>Hello <em>emphasized</em> text</p>")
        assert _get_text_content(element) == "Hello emphasized text"
    
    def test_empty_element(self):
        import xml.etree.ElementTree as ET
        element = ET.fromstring("<p></p>")
        assert _get_text_content(element) == ""
    
    def test_none_element(self):
        assert _get_text_content(None) == ""


class TestParseElifeXml:
    def test_parse_minimal_xml(self):
        xml_content = '''<?xml version="1.0" encoding="UTF-8"?>
        <article>
            <front>
                <article-meta>
                    <title-group>
                        <article-title>Test Article Title</article-title>
                    </title-group>
                    <abstract>
                        <p>This is the abstract.</p>
                    </abstract>
                </article-meta>
            </front>
            <body>
                <sec>
                    <title>Introduction</title>
                    <p>This is the introduction.</p>
                </sec>
            </body>
        </article>'''
        
        article_text, peer_reviews = _parse_elife_xml(xml_content)
        
        assert "Test Article Title" in article_text
        assert "This is the abstract" in article_text
        assert "Introduction" in article_text
        assert "This is the introduction" in article_text
        assert peer_reviews == "No peer reviews found in this XML file."
    
    def test_parse_xml_with_reviews(self):
        xml_content = '''<?xml version="1.0" encoding="UTF-8"?>
        <article>
            <front>
                <article-meta>
                    <title-group>
                        <article-title>Test Article</article-title>
                    </title-group>
                </article-meta>
            </front>
            <sub-article article-type="referee-report">
                <front-stub>
                    <article-meta>
                        <title-group>
                            <article-title>Reviewer Report 1</article-title>
                        </title-group>
                    </article-meta>
                </front-stub>
                <body>
                    <sec>
                        <title>Review Comments</title>
                        <p>This paper is excellent.</p>
                    </sec>
                </body>
            </sub-article>
        </article>'''
        
        article_text, peer_reviews = _parse_elife_xml(xml_content)
        
        assert "Test Article" in article_text
        assert "Reviewer Report 1" in peer_reviews
        assert "This paper is excellent" in peer_reviews


class TestDownloadElifeXml:
    @patch('ai_peer_review.elife_parser.requests.get')
    def test_download_success(self, mock_get):
        # Mock the requests.get response
        mock_response = Mock()
        mock_response.text = '''<?xml version="1.0" encoding="UTF-8"?>
        <article>
            <front>
                <article-meta>
                    <title-group>
                        <article-title>Test Article</article-title>
                    </title-group>
                </article-meta>
            </front>
        </article>'''
        mock_get.return_value = mock_response
        
        with tempfile.TemporaryDirectory() as temp_dir:
            url = "https://github.com/elifesciences/elife-article-xml/blob/master/preprints/test-article.xml"
            article_file, reviews_file = download_elife_xml(url, temp_dir)
            
            # Check that files were created
            assert Path(article_file).exists()
            assert Path(reviews_file).exists()
            
            # Check file contents
            with open(article_file, 'r') as f:
                content = f.read()
                assert "Test Article" in content
            
            with open(reviews_file, 'r') as f:
                content = f.read()
                assert "No peer reviews found" in content
    
    @patch('ai_peer_review.elife_parser.requests.get')
    def test_download_http_error(self, mock_get):
        mock_get.side_effect = requests.HTTPError("404 Not Found")
        
        with tempfile.TemporaryDirectory() as temp_dir:
            url = "https://github.com/user/repo/blob/main/nonexistent.xml"
            
            with pytest.raises(requests.HTTPError):
                download_elife_xml(url, temp_dir)
    
    def test_directory_creation(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            with patch('ai_peer_review.elife_parser.requests.get') as mock_get:
                mock_response = Mock()
                mock_response.text = '<article></article>'
                mock_get.return_value = mock_response
                
                url = "https://github.com/user/repo/blob/main/test-file.xml"
                download_elife_xml(url, temp_dir)
                
                # Check that directory structure was created
                expected_dir = Path(temp_dir) / "test-file"
                assert expected_dir.exists()
                assert expected_dir.is_dir()