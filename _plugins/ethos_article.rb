# frozen_string_literal: true
#
# The Aspiring Ethos as a document, rendered from the canonical source at build time.
#
# The operator's text is vendored, unedited, at `docs/ethos/THE_ASPIRING_ETHOS.md`. This
# plugin reads that one file during the Jekyll build and renders it as an article — real
# section headings, paragraphs, emphasis, and the mark the document's own embedded PNG data
# carries — so the site serves a readable document without keeping a second, hand-maintained
# copy of the words. The `{% ethos_article %}` tag is what a page writes; it holds no text of
# its own.
#
# What is converted is markup and only markup: an ATX heading, a paragraph, `**strong**`,
# `*emphasis*`, a two-space hard line break, and a reference image whose definition is the
# embedded data URI. The words, their order and their punctuation are left exactly as
# authored, and anything the converter does not recognise is emitted as the text it is.
#
# One heading is placed rather than printed: the document's own title. The page carries that
# title as its single first-level heading, so the article does not print it a second time
# underneath, and its sub-title is rendered at h2 one level below it.
#
# Nothing here reads the clock, the environment or the network, and nothing here writes to
# the repository: the build reads one file and renders it. `scripts/docs/check_ethos_fidelity.py`
# is what proves the bytes on the page are the bytes of the vendored copy.
#
# The same plugin serves the original file itself, unchanged, at /ethos/THE_ASPIRING_ETHOS.md
# so the page can offer it for download. That is the vendored file, not a copy of it.

require "cgi"

module TheoryCloudDocs
  ETHOS_DIRECTORY = "docs/ethos"
  ETHOS_FILE = "THE_ASPIRING_ETHOS.md"
  ETHOS_SERVED_PATH = "/ethos/THE_ASPIRING_ETHOS.md"
  ETHOS_SOURCE_URL = "/ethos/THE_ASPIRING_ETHOS.md"
  COMMENT = %r{<!--.*?-->}m

  # Renders the canonical source as an article. Pure: text in, HTML out.
  class EthosArticle
    def initialize(text)
      @lines = text.split("\n", -1)
      @definitions = {}
      @body = []
      @lines.each do |line|
        if (match = line.match(/\A\[([^\]]+)\]:\s*(.*)\z/))
          @definitions[match[1]] = match[2].strip
        else
          @body << line
        end
      end
    end

    def to_html
      html = []
      paragraph = []
      flush = lambda do
        next if paragraph.empty?

        html << "<p>#{paragraph.join}</p>"
        paragraph = []
      end

      @body.each do |line|
        if line.strip.empty?
          flush.call
        elsif (heading = line.match(/\A(\#{1,6})\s+(.*)\z/))
          flush.call
          tag = heading_tag(heading[1].length, heading[2].strip)
          html << tag unless tag.nil?
        else
          paragraph << inline(line)
        end
      end
      flush.call
      html.join("\n")
    end

    private

    # The page introduces the document with its own title as the page's one first-level
    # heading, so the document's own title heading is not printed a second time: a reader
    # would meet "The Aspiring Ethos" twice, once as the page's heading and once again
    # immediately beneath it. The heading that follows the title is the document's sub-title
    # and sits directly under the title the page carries, so it is rendered at h2; every other
    # heading renders one level below the document's own, so the document's own sections are h2
    # and its own sub-sections are h3, and the outline never skips a level.
    def heading_tag(level, title)
      if !@title_printed && level == 1
        @title_printed = true
        @sub_title = true
        return nil
      end
      depth = level + 1
      if @sub_title
        @sub_title = false
        depth = 2 if level == 2
      end
      depth = [depth, 6].min
      "<h#{depth} id=\"#{slug(title)}\">#{inline(title)}</h#{depth}>"
    end

    def slug(title)
      plain = title.gsub(/\*+/, "").gsub(/!\[[^\]]*\]\[[^\]]+\]/, "").downcase
      plain = plain.gsub(/[^a-z0-9]+/, "-").gsub(/\A-+|-+\z/, "")
      plain = "section" if plain.empty?
      @slugs ||= {}
      @slugs[plain] = @slugs.fetch(plain, 0) + 1
      @slugs[plain] > 1 ? "#{plain}-#{@slugs[plain]}" : plain
    end

    # One line of the document as inline HTML: the text as authored, with its own emphasis,
    # its own hard line break and its own image turned into markup.
    def inline(line)
      hard_break = line.end_with?("  ")
      text = escape(line.sub(/[ \t]+\z/, ""))
      text = text.gsub(/!\[([^\]]*)\]\[([^\]]+)\]/) do
        alt = Regexp.last_match(1)
        source = @definitions[Regexp.last_match(2)]
        next Regexp.last_match(0) if source.nil?

        # A reference definition wraps its address in angle brackets; the address itself is
        # what belongs in the attribute, and the document embeds it as its own data.
        source = source.sub(/\A<(.*)>\z/, '\\1')
        "<img class=\"ethos-mark\" src=\"#{source}\" alt=\"#{alt}\" width=\"33\" height=\"33\">"
      end
      text = text.gsub(/\*\*(.+?)\*\*/) { "<strong>#{Regexp.last_match(1)}</strong>" }
      text = text.gsub(/\*(.+?)\*/) { "<em>#{Regexp.last_match(1)}</em>" }
      hard_break ? "#{text}<br>" : text
    end

    def escape(text)
      text.gsub("&", "&amp;").gsub("<", "&lt;").gsub(">", "&gt;")
    end
  end

  # {% ethos_article %} — the article, read from the vendored copy at build time.
  class EthosArticleTag < Liquid::Tag
    def render(context)
      site = context.registers[:site]
      path = File.join(site.source, ETHOS_DIRECTORY, ETHOS_FILE)
      unless File.file?(path)
        raise Jekyll::Errors::FatalException,
              "ethos_article: the vendored canonical copy is missing: #{ETHOS_DIRECTORY}/#{ETHOS_FILE}"
      end

      article = EthosArticle.new(File.read(path, encoding: "utf-8")).to_html
      "<div class=\"ethos-article\" markdown=\"0\">\n#{article}\n</div>"
    end
  end

  # The original file, served unchanged for the page's download link.
  class EthosSourceFile < Jekyll::StaticFile
    def url
      ETHOS_SERVED_PATH
    end

    def destination(destination)
      File.join(destination, ETHOS_DIRECTORY.split("/").last, ETHOS_FILE)
    end
  end
end

Liquid::Template.register_tag("ethos_article", TheoryCloudDocs::EthosArticleTag)

Jekyll::Hooks.register :site, :post_read do |site|
  source = File.join(site.source, TheoryCloudDocs::ETHOS_DIRECTORY, TheoryCloudDocs::ETHOS_FILE)
  next unless File.file?(source)

  site.static_files << TheoryCloudDocs::EthosSourceFile.new(
    site, site.source, TheoryCloudDocs::ETHOS_DIRECTORY, TheoryCloudDocs::ETHOS_FILE
  )
end
