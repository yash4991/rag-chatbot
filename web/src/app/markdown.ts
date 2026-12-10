import { Injectable, SecurityContext, inject } from '@angular/core';
import { DomSanitizer, SafeHtml } from '@angular/platform-browser';
import { marked } from 'marked';

/**
 * Render LLM output (untrusted) as Markdown and turn [S1] markers into clickable citation chips.
 *
 * Order matters for safety:
 * 1. Markdown -> HTML
 * 2. Angular's sanitizer removes scripts, event handlers and other dangerous HTML
 * 3. Only then do we insert our own fixed <button> markup for the plain-text [S1] markers
 */
@Injectable({ providedIn: 'root' })
export class MarkdownRenderer {
  private readonly sanitizer = inject(DomSanitizer);

  /** `knownSources` null means the sources weren't saved (older answers): plain labels. */
  render(markdown: string, knownSources: string[] | null = []): SafeHtml {
    const html = marked.parse(markdown, { async: false, gfm: true, breaks: false });
    const clean = this.sanitizer.sanitize(SecurityContext.HTML, html) ?? '';
    const withChips = clean.replace(/\[(S\d+)\]/g, (match, id: string) => {
      if (knownSources === null) {
        return `<span class="cite" title="Sources weren't saved for this older answer">${id}</span>`;
      }
      return knownSources.includes(id)
        ? `<button type="button" class="cite" data-source="${id}">${id}</button>`
        : `<span class="cite cite-unknown" title="Not one of the retrieved sources">${id}</span>`;
    });
    return this.sanitizer.bypassSecurityTrustHtml(withChips);
  }
}
