# Third-party notices: Equa app

The liquid-glass look of `index.html` is our own vanilla-JS implementation. Its techniques come from these MIT-licensed projects:

| Project | What we took | License |
|---|---|---|
| [nikdelvin/liquid-glass](https://github.com/nikdelvin/liquid-glass) | SVG displacement map fed to `backdrop-filter: url(#…)`, with RGB-split chromatic aberration (three `feDisplacementMap` passes recombined with screen blends) | MIT |
| [rdev/liquid-glass-react](https://github.com/rdev/liquid-glass-react) (adapted from [shuding/liquid-glass](https://github.com/shuding/liquid-glass)) | rounded-rectangle SDF that drives the edge displacement, generated on a canvas | MIT |
| [burakozyurt/liquid-glass-bottom-nav-bar](https://github.com/burakozyurt/liquid-glass-bottom-nav-bar) | interaction design: a floating capsule tab bar, a spring-driven selection pill with squash and stretch, scroll-to-minimize, a reduced-motion and reduced-transparency fallback | MIT |

No source files were copied verbatim. The MIT notices of the projects above apply to the adapted techniques:

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.
