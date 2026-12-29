"""
Repair Manifest Generator

Creates actionable JSON manifests from detected findings.
Each manifest contains exact steps, file paths, and code snippets
that a developer can apply to fix the detected issues.

Pure logic: no network, no database, no framework imports.
"""

from typing import Any
from datetime import datetime
from modules.site_findings import (
    extract_additional_findings,
    merge_findings,
    extract_category_scores,
)


# ---------------------------------------------------------------------------
# Repair action definitions per finding ID
# Each entry: {finding_id: {actions: [...], platform_notes: {...}}}
# ---------------------------------------------------------------------------

REPAIR_ACTIONS = {
    "no_ssl": {
        "title": "Install valid SSL certificate",
        "actions": [
            {
                "step": 1,
                "description": "Check current certificate status",
                "command": "openssl s_client -connect {host}:443 -servername {host} </dev/null 2>/dev/null | openssl x509 -noout -dates -subject -issuer",
                "file": None,
                "expected_result": "Valid certificate dates and matching hostname"
            },
            {
                "step": 2,
                "description": "Install Let's Encrypt certificate (Apache)",
                "command": "sudo certbot --apache -d {host} -d www.{host}",
                "file": "/etc/apache2/sites-available/{host}.conf",
                "expected_result": "Certificate installed and auto-renewal configured"
            },
            {
                "step": 3,
                "description": "Install Let's Encrypt certificate (Nginx)",
                "command": "sudo certbot --nginx -d {host} -d www.{host}",
                "file": "/etc/nginx/sites-available/{host}",
                "expected_result": "Certificate installed and auto-renewal configured"
            },
            {
                "step": 4,
                "description": "Force HTTPS redirect",
                "command": "Add to .htaccess or server block",
                "file": ".htaccess / nginx.conf",
                "code_snippet": "RewriteEngine On\nRewriteCond %{HTTPS} off\nRewriteRule ^(.*)$ https://%{HTTP_HOST}%{REQUEST_URI} [L,R=301]",
                "expected_result": "All HTTP traffic redirects to HTTPS"
            },
            {
                "step": 5,
                "description": "Verify certificate and renewal",
                "command": "sudo certbot renew --dry-run",
                "file": None,
                "expected_result": "Renewal test passes"
            }
        ],
        "platform_notes": {
            "wordpress": "Use Really Simple SSL plugin after cert install",
            "cloudflare": "Set SSL/TLS to 'Full (Strict)' in Cloudflare dashboard",
            "cpanel": "Use AutoSSL feature in cPanel > SSL/TLS Status"
        }
    },

    "mixed_content": {
        "title": "Fix mixed content (HTTP resources on HTTPS page)",
        "actions": [
            {
                "step": 1,
                "description": "Identify all mixed content URLs",
                "command": "grep -r 'http://' --include='*.html' --include='*.php' --include='*.js' --include='*.css' . | grep -v 'https://'",
                "file": None,
                "expected_result": "List of all HTTP URLs in codebase"
            },
            {
                "step": 2,
                "description": "Replace HTTP with HTTPS or protocol-relative URLs",
                "command": "sed -i 's|http://|//|g' **/*.html **/*.php **/*.js **/*.css",
                "file": "All template and asset files",
                "expected_result": "No hardcoded http:// URLs remain"
            },
            {
                "step": 3,
                "description": "WordPress: Update database URLs",
                "command": "wp search-replace 'http://{domain}' 'https://{domain}' --skip-columns=guid",
                "file": "WordPress database",
                "expected_result": "All internal URLs updated to HTTPS"
            },
            {
                "step": 4,
                "description": "Add Content-Security-Policy header",
                "file": ".htaccess / nginx.conf",
                "code_snippet": "Header always set Content-Security-Policy \"upgrade-insecure-requests;\"",
                "expected_result": "Browsers automatically upgrade HTTP requests to HTTPS"
            },
            {
                "step": 5,
                "description": "Verify with browser dev tools",
                "command": "Open site in Chrome > DevTools > Console > look for Mixed Content warnings",
                "file": None,
                "expected_result": "Zero mixed content warnings"
            }
        ],
        "platform_notes": {
            "wordpress": "Use Better Search Replace or Velvet Blues Update URLs plugins",
            "cloudflare": "Enable 'Automatic HTTPS Rewrites' in Cloudflare SSL/TLS settings",
            "static_site": "Update all asset references in build output"
        }
    },

    "broken_links": {
        "title": "Fix broken internal links",
        "actions": [
            {
                "step": 1,
                "description": "Find all broken links",
                "command": "npx broken-link-checker https://{domain} --only-404 --filter-level 2",
                "file": None,
                "expected_result": "List of broken internal URLs with referrer pages"
            },
            {
                "step": 2,
                "description": "Fix each broken link: redirect or update",
                "command": "For moved pages: add 301 redirect. For deleted: update referrer links.",
                "file": ".htaccess / nginx.conf / template files",
                "code_snippet": "# .htaccess example\nRedirect 301 /old-page.html /new-page.html\n\n# nginx example\nlocation /old-page.html { return 301 /new-page.html; }",
                "expected_result": "All broken links resolve to valid pages"
            },
            {
                "step": 3,
                "description": "WordPress: Fix with Redirection plugin",
                "command": "Install Redirection plugin > add 301 redirects for each broken URL",
                "file": "WordPress admin",
                "expected_result": "Redirects active and tested"
            },
            {
                "step": 4,
                "description": "Re-run link checker to verify",
                "command": "npx broken-link-checker https://{domain} --only-404",
                "file": None,
                "expected_result": "Zero 404 internal links"
            }
        ],
        "platform_notes": {
            "wordpress": "Redirection plugin is the standard solution",
            "static_site": "Update links in source files and rebuild",
            "shopify": "Use URL Redirects in Online Store > Navigation"
        }
    },

    "page_error": {
        "title": "Fix page errors (4xx/5xx responses)",
        "actions": [
            {
                "step": 1,
                "description": "Identify error URLs and codes",
                "command": "Check server logs: grep ' 4[0-9][0-9] \\| 5[0-9][0-9] ' /var/log/nginx/access.log",
                "file": "Server access/error logs",
                "expected_result": "List of error URLs with HTTP codes"
            },
            {
                "step": 2,
                "description": "Fix 404 errors: add redirect or restore content",
                "command": "Add 301 redirect for moved pages",
                "file": ".htaccess / nginx.conf",
                "code_snippet": "Redirect 301 /missing-page /correct-page",
                "expected_result": "Former 404 URLs now redirect"
            },
            {
                "step": 3,
                "description": "Fix 500 errors: check error logs",
                "command": "tail -100 /var/log/nginx/error.log /var/log/php-fpm/error.log",
                "file": "Server error logs",
                "expected_result": "Root cause identified (PHP error, DB connection, permissions)"
            },
            {
                "step": 4,
                "description": "Fix root cause of 500 errors",
                "command": "Apply specific fix based on error log",
                "file": "Application code / config",
                "expected_result": "Page loads with 200 OK"
            },
            {
                "step": 5,
                "description": "Verify all pages return 200",
                "command": "npx broken-link-checker https://{domain} --filter-level 2",
                "file": None,
                "expected_result": "No 4xx/5xx responses on internal links"
            }
        ],
        "platform_notes": {
            "wordpress": "Check PHP error log, disable plugins one by one to isolate",
            "static_site": "Ensure all source files build correctly"
        }
    },

    "js_errors": {
        "title": "Fix JavaScript errors",
        "actions": [
            {
                "step": 1,
                "description": "Capture console errors",
                "command": "Open in Chrome DevTools > Console > reload > note red errors",
                "file": None,
                "expected_result": "List of JS errors with file:line references"
            },
            {
                "step": 2,
                "description": "Fix first error first (cascading)",
                "command": "Edit the file at the reported line",
                "file": "Referenced JS file",
                "expected_result": "First error resolved"
            },
            {
                "step": 3,
                "description": "Common: jQuery not loaded before plugins",
                "command": "Ensure jQuery loads before dependent scripts",
                "file": "Header/footer template",
                "code_snippet": "<script src='https://code.jquery.com/jquery-3.7.1.min.js'></script>\n<!-- then plugins -->",
                "expected_result": "jQuery-dependent plugins work"
            },
            {
                "step": 4,
                "description": "Common: missing DOM element for selector",
                "command": "Add null checks or defer script until DOM ready",
                "file": "JS file",
                "code_snippet": "document.addEventListener('DOMContentLoaded', () => {\n  const el = document.querySelector('.my-element');\n  if (el) { /* use el */ }\n});",
                "expected_result": "No 'Cannot read property of null' errors"
            },
            {
                "step": 5,
                "description": "Re-test in browser",
                "command": "Reload with DevTools Console open",
                "file": None,
                "expected_result": "Zero red console errors"
            }
        ],
        "platform_notes": {
            "wordpress": "Check theme JS and plugin conflicts; use Health Check plugin",
            "wp_plugin": "Disable plugins one by one to isolate"
        }
    },

    "no_viewport": {
        "title": "Add missing viewport meta tag",
        "actions": [
            {
                "step": 1,
                "description": "Add viewport tag to HTML head",
                "command": "Edit base template/head file",
                "file": "header.php / index.html / base.html / layout.html",
                "code_snippet": "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
                "expected_result": "Viewport tag present in rendered HTML"
            },
            {
                "step": 2,
                "description": "Verify mobile rendering",
                "command": "Chrome DevTools > Device Toolbar (Ctrl+Shift+M) > test on mobile",
                "file": None,
                "expected_result": "Content fits screen without horizontal scroll"
            },
            {
                "step": 3,
                "description": "WordPress: Check theme or add to functions.php",
                "command": "Add to theme's header.php or use hook",
                "file": "header.php or functions.php",
                "code_snippet": "add_action('wp_head', function() {\n  echo '<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">';\n});",
                "expected_result": "Tag appears on all pages"
            }
        ],
        "platform_notes": {
            "wordpress": "Most modern themes include this; check child theme header.php",
            "wix/squarespace": "Check mobile settings in builder",
            "static_site": "Add to base layout template"
        }
    },

    "slow_lcp": {
        "title": "Improve Largest Contentful Paint",
        "actions": [
            {
                "step": 1,
                "description": "Identify LCP element",
                "command": "Chrome DevTools > Performance > record load > check LCP element",
                "file": None,
                "expected_result": "Know which element is LCP (image, text block, etc.)"
            },
            {
                "step": 2,
                "description": "If LCP is image: optimize and preload",
                "command": "Convert to WebP, resize to display size, add preload",
                "file": "HTML head / template",
                "code_snippet": "<link rel=\"preload\" as=\"image\" href=\"/hero.webp\" type=\"image/webp\">",
                "expected_result": "LCP image loads early and fast"
            },
            {
                "step": 3,
                "description": "If LCP is text: remove render-blocking resources",
                "command": "Defer non-critical CSS/JS, inline critical CSS",
                "file": "HTML head",
                "code_snippet": "<style>/* critical CSS inlined */</style>\n<link rel=\"preload\" href=\"/styles.css\" as=\"style\" onload=\"this.onload=null;this.rel='stylesheet'\">",
                "expected_result": "Text visible sooner"
            },
            {
                "step": 4,
                "description": "Enable server compression and caching",
                "command": "Configure gzip/brotli and cache headers",
                "file": "nginx.conf / .htaccess",
                "code_snippet": "# nginx\ngzip on; gzip_types text/css application/javascript;\nexpires 1y;\n\n# .htaccess\n<IfModule mod_deflate.c> AddOutputFilterByType DEFLATE text/css application/javascript </IfModule>\n<IfModule mod_expires.c> ExpiresActive On ExpiresDefault \"access plus 1 year\" </IfModule>",
                "expected_result": "Faster server response and cached assets"
            },
            {
                "step": 5,
                "description": "Re-run PageSpeed and verify LCP < 2.5s",
                "command": "pagespeed.web.dev or this tool's Re-run Assessment",
                "file": None,
                "expected_result": "LCP under 2.5s (green)"
            }
        ],
        "platform_notes": {
            "wordpress": "Use Autoptimize + WP Rocket or LiteSpeed Cache for CSS/JS optimization",
            "cloudflare": "Enable Automatic Platform Optimization (APO)"
        }
    },

    "layout_shift": {
        "title": "Fix Cumulative Layout Shift",
        "actions": [
            {
                "step": 1,
                "description": "Identify shifting elements",
                "command": "Chrome DevTools > Performance > check Layout Shifts track > click shifts to see elements",
                "file": None,
                "expected_result": "List of elements causing CLS"
            },
            {
                "step": 2,
                "description": "Add width/height to images",
                "command": "Add explicit dimensions to all img tags",
                "file": "HTML templates / content",
                "code_snippet": "<img src=\"/image.jpg\" width=\"800\" height=\"600\" alt=\"...\">",
                "expected_result": "Browser reserves space before image loads"
            },
            {
                "step": 3,
                "description": "Reserve space for ads/embeds",
                "command": "Add min-height or aspect-ratio to ad containers",
                "file": "CSS / template",
                "code_snippet": ".ad-slot { min-height: 250px; } /* or */ .video-embed { aspect-ratio: 16/9; }",
                "expected_result": "No shift when ads/embeds load"
            },
            {
                "step": 4,
                "description": "Avoid inserting content above existing content",
                "command": "Use CSS transform for animations instead of changing layout",
                "file": "CSS / JS",
                "expected_result": "No unexpected layout shifts"
            },
            {
                "step": 5,
                "description": "Verify CLS < 0.1",
                "command": "Re-run PageSpeed or Chrome DevTools Performance",
                "file": None,
                "expected_result": "CLS score under 0.1 (green)"
            }
        ],
        "platform_notes": {
            "wordpress": "Set image dimensions in media library; avoid dynamic content injection above fold"
        }
    },

    "blocking_time": {
        "title": "Reduce Total Blocking Time",
        "actions": [
            {
                "step": 1,
                "description": "Identify long tasks",
                "command": "Chrome DevTools > Performance > Main thread > look for red triangles (long tasks >50ms)",
                "file": None,
                "expected_result": "List of scripts causing blocking"
            },
            {
                "step": 2,
                "description": "Defer non-critical JavaScript",
                "command": "Add defer to script tags not needed for initial render",
                "file": "HTML templates",
                "code_snippet": "<script src=\"/analytics.js\" defer></script>\n<script src=\"/chat-widget.js\" defer></script>",
                "expected_result": "Non-critical JS loads after page interactive"
            },
            {
                "step": 3,
                "description": "Remove unused JavaScript",
                "command": "Chrome DevTools > Coverage tab > find unused code > remove or split",
                "file": "JS bundles",
                "expected_result": "Smaller JS payload"
            },
            {
                "step": 4,
                "description": "Code-split large bundles",
                "command": "Use dynamic imports for heavy modules",
                "file": "JS source / build config",
                "code_snippet": "const HeavyModule = await import('./HeavyModule.js');",
                "expected_result": "Main thread free sooner"
            },
            {
                "step": 5,
                "description": "Verify TBT < 200ms",
                "command": "Re-run PageSpeed",
                "file": None,
                "expected_result": "Total Blocking Time under 200ms"
            }
        ],
        "platform_notes": {
            "wordpress": "WP Rocket / LiteSpeed Cache: enable 'Load JS deferred'; remove unused plugins"
        }
    },

    "no_title": {
        "title": "Add missing page titles",
        "actions": [
            {
                "step": 1,
                "description": "Identify pages without titles",
                "command": "Crawl site and find pages missing <title> tag",
                "file": None,
                "expected_result": "List of URLs needing titles"
            },
            {
                "step": 2,
                "description": "Add unique descriptive titles",
                "command": "Edit each page template",
                "file": "Page templates / CMS",
                "code_snippet": "<title>Service Name | Business Name | City</title>",
                "expected_result": "Every page has unique, descriptive title"
            },
            {
                "step": 3,
                "description": "WordPress: Use Yoast/RankMath SEO plugin",
                "command": "Install plugin > set title templates",
                "file": "WordPress admin",
                "expected_result": "Auto-generated titles from templates"
            }
        ],
        "platform_notes": {
            "wordpress": "Yoast SEO or RankMath handles this automatically"
        }
    },

    "no_meta_description": {
        "title": "Add missing meta descriptions",
        "actions": [
            {
                "step": 1,
                "description": "Identify pages without meta descriptions",
                "command": "Crawl site and find pages missing <meta name=\"description\">",
                "file": None,
                "expected_result": "List of URLs needing descriptions"
            },
            {
                "step": 2,
                "description": "Add compelling descriptions (150-160 chars)",
                "command": "Edit each page template",
                "file": "Page templates / CMS",
                "code_snippet": "<meta name=\"description\" content=\"Professional plumbing services in Norwich. 24/7 emergency repairs, installations, and maintenance. Call now for free quote.\">",
                "expected_result": "Every page has unique, click-worthy description"
            },
            {
                "step": 3,
                "description": "WordPress: Use Yoast/RankMath SEO plugin",
                "command": "Install plugin > set description templates or edit per page",
                "file": "WordPress admin",
                "expected_result": "Auto-generated or manually set descriptions"
            }
        ],
        "platform_notes": {
            "wordpress": "Yoast SEO or RankMath handles this automatically"
        }
    },

    "no_lang": {
        "title": "Declare page language",
        "actions": [
            {
                "step": 1,
                "description": "Add lang attribute to HTML tag",
                "command": "Edit base template",
                "file": "header.php / index.html / base.html",
                "code_snippet": "<html lang=\"en\">  <!-- or nl, de, fr, etc. -->",
                "expected_result": "Screen readers use correct language"
            }
        ],
        "platform_notes": {
            "wordpress": "Add to theme's header.php or use language_attributes() function"
        }
    },

    "missing_alt": {
        "title": "Add alt text to images",
        "actions": [
            {
                "step": 1,
                "description": "Find images without alt text",
                "command": "grep -r '<img' --include='*.html' --include='*.php' | grep -v 'alt='",
                "file": "Templates / content",
                "expected_result": "List of images missing alt"
            },
            {
                "step": 2,
                "description": "Add descriptive alt text",
                "command": "Edit each img tag",
                "file": "Templates / CMS content",
                "code_snippet": "<img src=\"/team.jpg\" alt=\"Our team of certified plumbers in Norwich office\">",
                "expected_result": "All images have meaningful alt text"
            },
            {
                "step": 3,
                "description": "WordPress: Bulk edit in Media Library",
                "command": "Media > Library > edit each image > add Alt Text",
                "file": "WordPress admin",
                "expected_result": "Alt text stored in database"
            }
        ],
        "platform_notes": {
            "wordpress": "Yoast SEO shows images missing alt in content analysis"
        }
    },

    "low_contrast": {
        "title": "Fix low color contrast",
        "actions": [
            {
                "step": 1,
                "description": "Identify failing color pairs",
                "command": "Chrome DevTools > Elements > select element > check contrast in Computed styles",
                "file": None,
                "expected_result": "List of elements with contrast ratios"
            },
            {
                "step": 2,
                "description": "Adjust colors to meet 4.5:1 (AA) or 7:1 (AAA)",
                "command": "Darken text or lighten background in CSS",
                "file": "CSS files",
                "code_snippet": "/* Before: #999 on #fff = 2.8:1 FAIL */\n/* After: #595959 on #fff = 7:1 PASS */\n.text-muted { color: #595959; }",
                "expected_result": "All text meets WCAG AA contrast"
            },
            {
                "step": 3,
                "description": "Verify with axe DevTools or WAVE",
                "command": "Install axe DevTools extension > scan page",
                "file": None,
                "expected_result": "Zero contrast violations"
            }
        ],
        "platform_notes": {}
    },

    "unlabelled_links": {
        "title": "Add accessible link text",
        "actions": [
            {
                "step": 1,
                "description": "Find links without readable text",
                "command": "Check for: <a href=\"...\"> <img></a> or <a href=\"...\"> </a> (empty)",
                "file": "Templates",
                "expected_result": "List of problematic links"
            },
            {
                "step": 2,
                "description": "Add text content or aria-label",
                "command": "Edit link HTML",
                "file": "Templates",
                "code_snippet": "<!-- Before -->\n<a href=\"/contact\"><img src=\"icon.png\"></a>\n<!-- After -->\n<a href=\"/contact\"><img src=\"icon.png\" alt=\"\"> Contact Us</a>\n<!-- Or -->\n<a href=\"/contact\" aria-label=\"Contact Us\"><img src=\"icon.png\"></a>",
                "expected_result": "All links have accessible names"
            }
        ],
        "platform_notes": {}
    },

    "vague_link_text": {
        "title": "Replace vague link text",
        "actions": [
            {
                "step": 1,
                "description": "Find 'click here', 'read more', 'learn more' links",
                "command": "grep -r -i 'click here\\|read more\\|learn more' --include='*.html' --include='*.php'",
                "file": "Templates / content",
                "expected_result": "List of vague links"
            },
            {
                "step": 2,
                "description": "Replace with descriptive text",
                "command": "Edit link text to describe destination",
                "file": "Templates / CMS content",
                "code_snippet": "<!-- Before -->\n<a href=\"/services\">Read more</a>\n<!-- After -->\n<a href=\"/services\">View all plumbing services</a>",
                "expected_result": "All links describe their destination"
            }
        ],
        "platform_notes": {}
    },

    "uncrawlable_links": {
        "title": "Make links crawlable",
        "actions": [
            {
                "step": 1,
                "description": "Find JavaScript-only navigation",
                "command": "Check for <a onclick=\"...\"> or <div onclick=\"location.href=...\">",
                "file": "Templates / JS",
                "expected_result": "List of uncrawlable navigation elements"
            },
            {
                "step": 2,
                "description": "Replace with standard <a href> links",
                "command": "Convert JS navigation to real links",
                "file": "Templates",
                "code_snippet": "<!-- Before -->\n<div class=\"nav-item\" onclick=\"goTo('/services')\">Services</div>\n<!-- After -->\n<a href=\"/services\" class=\"nav-item\">Services</a>",
                "expected_result": "All navigation is crawlable"
            }
        ],
        "platform_notes": {}
    },

    "oversized_images": {
        "title": "Resize oversized images",
        "actions": [
            {
                "step": 1,
                "description": "Identify oversized images",
                "command": "PageSpeed Insights > Opportunities > 'Properly size images'",
                "file": None,
                "expected_result": "List of images with potential savings"
            },
            {
                "step": 2,
                "description": "Resize to actual display dimensions",
                "command": "Use ImageMagick or online tool",
                "file": "Image files",
                "command": "convert large.jpg -resize 800x600 optimized.jpg",
                "expected_result": "Images match their display size"
            },
            {
                "step": 3,
                "description": "Add responsive images with srcset",
                "command": "Generate multiple sizes and use srcset",
                "file": "Templates",
                "code_snippet": "<img src=\"/img-400.jpg\" srcset=\"/img-400.jpg 400w, /img-800.jpg 800w\" sizes=\"(max-width: 600px) 400px, 800px\" alt=\"...\">",
                "expected_result": "Browser loads appropriate size"
            },
            {
                "step": 4,
                "description": "Enable lazy loading for below-fold images",
                "command": "Add loading=\"lazy\" to non-LCP images",
                "file": "Templates",
                "code_snippet": "<img src=\"/below-fold.jpg\" loading=\"lazy\" alt=\"...\">",
                "expected_result": "Non-critical images load later"
            },
            {
                "step": 5,
                "description": "WordPress: Use Smush or ShortPixel plugin",
                "command": "Install plugin > bulk optimize > enable lazy load",
                "file": "WordPress admin",
                "expected_result": "Automatic resize + WebP + lazy load"
            }
        ],
        "platform_notes": {
            "wordpress": "Smush, ShortPixel, EWWW Image Optimizer handle this automatically"
        }
    },

    "non_modern_images": {
        "title": "Convert images to modern formats (WebP/AVIF)",
        "actions": [
            {
                "step": 1,
                "description": "Identify non-WebP images",
                "command": "PageSpeed Insights > 'Serve images in next-gen formats'",
                "file": None,
                "expected_result": "List of images to convert"
            },
            {
                "step": 2,
                "description": "Convert JPEG/PNG to WebP",
                "command": "Use cwebp or online converter",
                "file": "Image files",
                "command": "cwebp -q 80 input.jpg -o output.webp",
                "expected_result": "WebP versions 25-35% smaller"
            },
            {
                "step": 3,
                "description": "Serve WebP with fallback",
                "command": "Use <picture> element",
                "file": "Templates",
                "code_snippet": "<picture>\n  <source srcset=\"/image.webp\" type=\"image/webp\">\n  <img src=\"/image.jpg\" alt=\"Description\">\n</picture>",
                "expected_result": "Modern browsers get WebP, others get JPEG/PNG"
            },
            {
                "step": 4,
                "description": "WordPress: Auto-convert with plugin",
                "command": "Install WebP Express or ShortPixel > enable WebP delivery",
                "file": "WordPress admin",
                "expected_result": "Automatic WebP conversion and serving"
            }
        ],
        "platform_notes": {
            "wordpress": "WebP Express (free) or ShortPixel (freemium) handle conversion + delivery",
            "cloudflare": "Enable 'WebP' in Cloudflare Polish"
        }
    },

    "unused_images": {
        "title": "Remove unused CSS images",
        "actions": [
            {
                "step": 1,
                "description": "Identify unused background images in CSS",
                "command": "PageSpeed Insights > 'Remove unused CSS' + check for background-image in unused rules",
                "file": None,
                "expected_result": "List of unused image references in CSS"
            },
            {
                "step": 2,
                "description": "Remove or comment out unused CSS rules",
                "command": "Edit CSS files",
                "file": "CSS files",
                "expected_result": "Smaller CSS, fewer image requests"
            }
        ],
        "platform_notes": {}
    },

    "missing_charset": {
        "title": "Declare character encoding",
        "actions": [
            {
                "step": 1,
                "description": "Add charset meta tag to head",
                "command": "Edit base template",
                "file": "header.php / index.html / base.html",
                "code_snippet": "<meta charset=\"UTF-8\">",
                "expected_result": "Charset declared early in head"
            },
            {
                "step": 2,
                "description": "Also set server header",
                "command": "Configure server",
                "file": "nginx.conf / .htaccess",
                "code_snippet": "# nginx\nadd_header Content-Type \"text/html; charset=utf-8\";\n\n# .htaccess\nAddDefaultCharset UTF-8",
                "expected_result": "Server also declares UTF-8"
            }
        ],
        "platform_notes": {}
    },

    "site_offline": {
        "title": "Recover offline website",
        "actions": [
            {
                "step": 1,
                "description": "Diagnose: DNS, hosting, or server issue",
                "command": "dig {domain} && curl -I https://{domain}",
                "file": None,
                "expected_result": "Know if DNS resolves, server responds"
            },
            {
                "step": 2,
                "description": "DNS issue: check registrar and nameservers",
                "command": "Login to domain registrar > verify nameservers point to hosting",
                "file": "Domain registrar dashboard",
                "expected_result": "Correct nameservers configured"
            },
            {
                "step": 3,
                "description": "Hosting issue: check account status",
                "command": "Login to hosting > check for suspension, expiration, resource limits",
                "file": "Hosting control panel",
                "expected_result": "Account active and unsuspended"
            },
            {
                "step": 4,
                "description": "Server issue: check web server and app",
                "command": "systemctl status nginx php-fpm mysql && check error logs",
                "file": "Server via SSH",
                "expected_result": "Services running, no critical errors"
            },
            {
                "step": 5,
                "description": "Restore from backup if content lost",
                "command": "Hosting panel > backups > restore latest working backup",
                "file": "Hosting panel",
                "expected_result": "Site files and database restored"
            },
            {
                "step": 6,
                "description": "Verify site loads and re-assess",
                "command": "Open in browser > this tool Re-run Assessment",
                "file": None,
                "expected_result": "Site accessible, assessment passes"
            }
        ],
        "platform_notes": {
            "wordpress": "If DB corrupted: restore wp-content + DB from backup",
            "cpanel": "Use JetBackup or built-in backup restore"
        }
    },
}


# ---------------------------------------------------------------------------
# Platform-specific manifest generators
# ---------------------------------------------------------------------------

def generate_wordpress_manifest(findings, domain):
    """Generate WordPress-specific repair manifest."""
    manifest = {
        "platform": "wordpress",
        "domain": domain,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "plugins_needed": [],
        "actions": [],
        "files_to_edit": [],
    }

    plugin_map = {
        "mixed_content": "Better Search Replace / Really Simple SSL",
        "broken_links": "Redirection",
        "no_ssl": "Really Simple SSL",
        "no_viewport": "Check theme (most modern themes include)",
        "oversized_images": "Smush / ShortPixel / EWWW Image Optimizer",
        "non_modern_images": "WebP Express / ShortPixel",
        "js_errors": "Health Check (for debugging)",
        "no_title": "Yoast SEO / RankMath",
        "no_meta_description": "Yoast SEO / RankMath",
        "missing_alt": "Yoast SEO (shows in analysis)",
        "site_offline": "UpdraftPlus / Backup plugin for restore",
    }

    for f in findings:
        fid = f.get("id")
        if fid in plugin_map and plugin_map[fid] not in manifest["plugins_needed"]:
            manifest["plugins_needed"].append(plugin_map[fid])

        if fid in REPAIR_ACTIONS:
            for action in REPAIR_ACTIONS[fid]["actions"]:
                manifest["actions"].append({
                    "finding": fid,
                    "step": action["step"],
                    "description": action["description"],
                    "file": action.get("file"),
                    "command": action.get("command"),
                    "code_snippet": action.get("code_snippet"),
                })

    return manifest


def generate_static_site_manifest(findings, domain):
    """Generate static site (HTML/CSS/JS) repair manifest."""
    manifest = {
        "platform": "static_site",
        "domain": domain,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "actions": [],
    }

    for f in findings:
        fid = f.get("id")
        if fid in REPAIR_ACTIONS:
            for action in REPAIR_ACTIONS[fid]["actions"]:
                manifest["actions"].append({
                    "finding": fid,
                    "step": action["step"],
                    "description": action["description"],
                    "file": action.get("file"),
                    "command": action.get("command"),
                    "code_snippet": action.get("code_snippet"),
                })

    return manifest


def generate_cloudflare_manifest(findings, domain):
    """Generate Cloudflare-specific configuration manifest."""
    manifest = {
        "platform": "cloudflare",
        "domain": domain,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "dashboard_settings": [],
        "page_rules": [],
        "workers_scripts": [],
    }

    settings_map = {
        "no_ssl": "SSL/TLS > Overview > Set to 'Full (Strict)'",
        "mixed_content": "SSL/TLS > Edge Certificates > Enable 'Automatic HTTPS Rewrites'",
        "oversized_images": "Speed > Optimization > Enable 'Polish' (Lossless/Lossy) + 'WebP'",
        "non_modern_images": "Speed > Optimization > Enable 'WebP'",
        "js_errors": "Speed > Optimization > Enable 'Rocket Loader' (test carefully)",
        "blocking_time": "Speed > Optimization > Enable 'Auto Minify' (JS, CSS, HTML)",
        "site_offline": "DNS > Ensure A/CNAME records point to correct origin",
    }

    for f in findings:
        fid = f.get("id")
        if fid in settings_map:
            manifest["dashboard_settings"].append({
                "finding": fid,
                "setting": settings_map[fid],
            })

    # Page Rules for common patterns
    if any(f.get("id") in ["no_ssl", "mixed_content"] for f in findings):
        manifest["page_rules"].append({
            "pattern": f"http://{domain}/*",
            "actions": ["Always Use HTTPS"],
        })
        manifest["page_rules"].append({
            "pattern": f"http://www.{domain}/*",
            "actions": ["Always Use HTTPS"],
        })

    return manifest


def generate_nginx_config(findings, domain):
    """Generate Nginx configuration snippets for findings."""
    snippets = []

    # SSL redirect
    if any(f.get("id") in ["no_ssl", "mixed_content"] for f in findings):
        snippets.append({
            "name": "force_https_redirect",
            "description": "Force HTTPS redirect for all HTTP traffic",
            "config": f"""server {{
    listen 80;
    server_name {domain} www.{domain};
    return 301 https://$server_name$request_uri;
}}""",
            "location": f"/etc/nginx/sites-available/{domain}"
        })

    # Security headers
    if any(f.get("id") in ["mixed_content", "js_errors"] for f in findings):
        snippets.append({
            "name": "security_headers",
            "description": "CSP and security headers to prevent mixed content and XSS",
            "config": """add_header Content-Security-Policy "upgrade-insecure-requests; default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'self';" always;
add_header X-Frame-Options "SAMEORIGIN" always;
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;""",
            "location": "Inside server block or /etc/nginx/snippets/security-headers.conf"
        })

    # Gzip compression
    if any(f.get("id") in ["slow_lcp", "blocking_time", "oversized_images"] for f in findings):
        snippets.append({
            "name": "gzip_compression",
            "description": "Enable gzip/brotli compression for text assets",
            "config": """gzip on;
gzip_vary on;
gzip_min_length 1024;
gzip_types text/plain text/css text/xml text/javascript application/javascript application/xml application/json image/svg+xml;
gzip_comp_level 6;""",
            "location": "/etc/nginx/nginx.conf (http block) or /etc/nginx/conf.d/gzip.conf"
        })

    # Cache headers
    if any(f.get("id") in ["slow_lcp", "oversized_images", "non_modern_images"] for f in findings):
        snippets.append({
            "name": "static_asset_caching",
            "description": "Long-term caching for static assets",
            "config": f"""location ~* \\.(jpg|jpeg|png|gif|ico|css|js|webp|avif|woff|woff2)$ {{
    expires 1y;
    add_header Cache-Control "public, immutable";
    access_log off;
}}""",
            "location": "Inside server block"
        })

    # Redirects for broken links
    broken_findings = [f for f in findings if f.get("id") == "broken_links"]
    if broken_findings:
        snippets.append({
            "name": "broken_link_redirects",
            "description": "301 redirects for known broken URLs (add each manually)",
            "config": """# Example redirects - replace with actual broken URLs
location = /old-page.html { return 301 /new-page.html; }
location = /old-folder/ { return 301 /new-folder/; }""",
            "location": "Inside server block"
        })

    return {
        "domain": domain,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "snippets": snippets,
    }


def generate_apache_htaccess(findings, domain):
    """Generate Apache .htaccess snippets for findings."""
    snippets = []

    # SSL redirect
    if any(f.get("id") in ["no_ssl", "mixed_content"] for f in findings):
        snippets.append({
            "name": "force_https_redirect",
            "description": "Force HTTPS redirect for all HTTP traffic",
            "config": f"""RewriteEngine On
RewriteCond %{{HTTPS}} off
RewriteRule ^(.*)$ https://%{{HTTP_HOST}}%{{REQUEST_URI}} [L,R=301]""",
            "location": f"/var/www/{domain}/.htaccess"
        })

    # Security headers
    if any(f.get("id") in ["mixed_content", "js_errors"] for f in findings):
        snippets.append({
            "name": "security_headers",
            "description": "CSP and security headers",
            "config": """<IfModule mod_headers.c>
    Header always set Content-Security-Policy "upgrade-insecure-requests; default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self' data:; connect-src 'self'; frame-ancestors 'self';"
    Header always set X-Frame-Options "SAMEORIGIN"
    Header always set X-Content-Type-Options "nosniff"
    Header always set Referrer-Policy "strict-origin-when-cross-origin"
</IfModule>""",
            "location": f"/var/www/{domain}/.htaccess"
        })

    # Compression
    if any(f.get("id") in ["slow_lcp", "blocking_time", "oversized_images"] for f in findings):
        snippets.append({
            "name": "compression",
            "description": "Enable gzip/deflate compression",
            "config": """<IfModule mod_deflate.c>
    AddOutputFilterByType DEFLATE text/plain text/html text/xml text/css text/javascript application/javascript application/json application/xml image/svg+xml
    DeflateCompressionLevel 6
</IfModule>""",
            "location": f"/var/www/{domain}/.htaccess"
        })

    # Caching
    if any(f.get("id") in ["slow_lcp", "oversized_images", "non_modern_images"] for f in findings):
        snippets.append({
            "name": "caching",
            "description": "Long-term caching for static assets",
            "config": """<IfModule mod_expires.c>
    ExpiresActive On
    ExpiresDefault "access plus 1 month"
    ExpiresByType image/jpg "access plus 1 year"
    ExpiresByType image/jpeg "access plus 1 year"
    ExpiresByType image/gif "access plus 1 year"
    ExpiresByType image/png "access plus 1 year"
    ExpiresByType image/webp "access plus 1 year"
    ExpiresByType image/avif "access plus 1 year"
    ExpiresByType text/css "access plus 1 year"
    ExpiresByType application/javascript "access plus 1 year"
    ExpiresByType application/x-javascript "access plus 1 year"
    ExpiresByType font/woff "access plus 1 year"
    ExpiresByType font/woff2 "access plus 1 year"
</IfModule>
<IfModule mod_headers.c>
    <FilesMatch "\\.(jpg|jpeg|png|gif|ico|css|js|webp|avif|woff|woff2)$">
        Header set Cache-Control "public, max-age=31536000, immutable"
    </FilesMatch>
</IfModule>""",
            "location": f"/var/www/{domain}/.htaccess"
        })

    return {
        "domain": domain,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "snippets": snippets,
    }


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------

def build_repair_manifest(lead, platform="all"):
    """
    Build a complete repair manifest for a lead.

    Args:
        lead: Lead object with assessment_findings, website_url, etc.
        platform: "all", "wordpress", "static_site", "cloudflare", "nginx", "apache"

    Returns:
        dict: Complete repair manifest with platform-specific sections
    """
    findings = lead.get("assessment_findings", []) if isinstance(lead, dict) else getattr(lead, "assessment_findings", [])
    domain = None
    if lead.get("website_url") if isinstance(lead, dict) else getattr(lead, "website_url", None):
        from urllib.parse import urlparse
        domain = urlparse(lead.get("website_url") if isinstance(lead, dict) else getattr(lead, "website_url")).hostname

    manifest = {
        "lead_id": lead.get("id") if isinstance(lead, dict) else getattr(lead, "id", None),
        "business_name": lead.get("company_name") if isinstance(lead, dict) else getattr(lead, "company_name", None),
        "domain": domain,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "findings_count": len(findings),
        "findings_summary": [
            {"id": f.get("id"), "label": f.get("label"), "severity": f.get("severity")}
            for f in findings
        ],
    }

    if platform in ("all", "wordpress"):
        manifest["wordpress"] = generate_wordpress_manifest(findings, domain)

    if platform in ("all", "static_site"):
        manifest["static_site"] = generate_static_site_manifest(findings, domain)

    if platform in ("all", "cloudflare"):
        manifest["cloudflare"] = generate_cloudflare_manifest(findings, domain)

    if platform in ("all", "nginx"):
        manifest["nginx"] = generate_nginx_config(findings, domain)

    if platform in ("all", "apache"):
        manifest["apache"] = generate_apache_htaccess(findings, domain)

    return manifest


def manifest_to_plain_text(manifest):
    """Convert manifest to human-readable plain text for email/quotes."""
    lines = [
        f"Repair Manifest for {manifest.get('business_name', 'Unknown Business')}",
        f"Domain: {manifest.get('domain', 'N/A')}",
        f"Generated: {manifest.get('generated_at', 'N/A')}",
        f"Findings: {manifest.get('findings_count', 0)} issues detected",
        "",
        "=== ISSUES SUMMARY ===",
    ]

    for f in manifest.get("findings_summary", []):
        lines.append(f"  [{f['severity'].upper()}] {f['label']} ({f['id']})")

    # Platform sections
    for platform in ["wordpress", "static_site", "cloudflare", "nginx", "apache"]:
        if platform not in manifest:
            continue
        lines.append(f"")
        lines.append(f"=== {platform.upper()} REPAIRS ===")

        section = manifest[platform]

        if platform == "wordpress":
            if section.get("plugins_needed"):
                lines.append("Plugins to install:")
                for p in section["plugins_needed"]:
                    lines.append(f"  - {p}")
            for action in section.get("actions", []):
                lines.append(f"  Step {action['step']}: {action['description']}")
                if action.get("file"):
                    lines.append(f"    File: {action['file']}")
                if action.get("command"):
                    lines.append(f"    Command: {action['command']}")
                if action.get("code_snippet"):
                    lines.append(f"    Code: {action['code_snippet'][:100]}...")

        elif platform in ("nginx", "apache"):
            for snippet in section.get("snippets", []):
                lines.append(f"  {snippet['name']}: {snippet['description']}")
                lines.append(f"    Location: {snippet['location']}")
                lines.append(f"    Config: {snippet['config'][:150]}...")

        elif platform == "cloudflare":
            for setting in section.get("dashboard_settings", []):
                lines.append(f"  Dashboard: {setting['setting']}")
            for rule in section.get("page_rules", []):
                lines.append(f"  Page Rule: {rule['pattern']} -> {rule['actions']}")

    return "\n".join(lines)


if __name__ == "__main__":
    # Quick test
    test_lead = {
        "id": 123,
        "company_name": "Test Business",
        "website_url": "https://example.com",
        "assessment_findings": [
            {"id": "no_ssl", "label": "No valid SSL certificate", "severity": "high"},
            {"id": "mixed_content", "label": "Mixed content", "severity": "high"},
            {"id": "slow_lcp", "label": "LCP too slow", "severity": "high"},
        ]
    }
    manifest = build_repair_manifest(test_lead, platform="all")
    import json
    print(json.dumps(manifest, indent=2))