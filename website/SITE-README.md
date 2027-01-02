# OMNI product website

Static HTML/CSS/JS, no dependencies or backend. `dist/` contains the complete deployment, including the actual RC4 and RC5 screenshots. `build.py` regenerates the six HTML pages and robots/sitemap/icon, preserving the handwritten CSS/JS and image. Update BASE before running if the origin changes. `python verify.py` validates page metadata/internal links; `node --check dist/demo.js` validates JavaScript. Run a static file server with the document root set to dist for local development. 

Live product information: https://omni-desktop-assistant.engr-ameena-3056.chatgpt.site/. Review product claims and privacy against each actual new candidate. This is not a signed installer or paid service, and the browser demo is simulated except for the browser clock. No third-party analytics, credential form or checkout included. See LAUNCH-PLAN.md.
