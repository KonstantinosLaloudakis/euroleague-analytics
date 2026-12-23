"""Draw docs/og-image.png, the preview shown when a link to the site is shared (run by hand after changing the text)."""
import os

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import FancyBboxPatch

TITLE = 'EuroLeague Analytics'
SUBTITLE = 'Every season since 2007-08  |  5,000+ games'
TOPICS = ['Player impact', 'Win probability', 'Shot quality', 'Title odds', 'MVP race']
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'docs', 'og-image.png')
W, H = 1200, 630  # the size social sites ask for


def draw(out=OUT):
    fig = plt.figure(figsize=(W / 100, H / 100), dpi=100, facecolor='#0f1117')
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    ax.axis('off')
    ax.text(W / 2, 440, TITLE, color='white', fontsize=58, fontweight='bold', ha='center', va='center')
    ax.text(W / 2, 340, SUBTITLE, color='#9ca3af', fontsize=25, ha='center', va='center')
    ax.imshow(np.linspace(0, 1, 256)[None], extent=[310, 890, 263, 273], aspect='auto',
              cmap=matplotlib.colors.LinearSegmentedColormap.from_list('bar', ['#a855f7', '#3b82f6']))
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    w, gap = 206, 14
    x = (W - len(TOPICS) * w - (len(TOPICS) - 1) * gap) / 2
    for t in TOPICS:
        ax.add_patch(FancyBboxPatch((x, 130), w, 84, boxstyle='round,pad=0,rounding_size=14',
                                    facecolor='#1a1b23', edgecolor='#2a2b35', linewidth=2))
        ax.text(x + w / 2, 172, t, color='#c3c8d1', fontsize=15, fontweight='bold', ha='center', va='center')
        x += w + gap
    fig.savefig(out, facecolor=fig.get_facecolor())
    plt.close(fig)


if __name__ == '__main__':
    draw()
    print(f'saved {OUT}')
