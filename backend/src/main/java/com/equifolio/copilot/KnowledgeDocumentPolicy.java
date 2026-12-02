package com.equifolio.copilot;

import java.text.Normalizer;
import java.util.regex.Pattern;

/** Admission policy for user-authored text; runs before embedding or persistence. */
final class KnowledgeDocumentPolicy {
  static final int MAX_CONTENT_LENGTH = 5000;
  private static final Pattern LINK = Pattern.compile(
      "(?:\\b(?:https?|ftp|file|mailto|javascript|data):|\\b[a-z][a-z0-9+.-]*:\\s*//|\\bwww\\.|"
          + "(?:[\\p{L}\\p{N}](?:[\\p{L}\\p{N}-]*[\\p{L}\\p{N}])?\\.)+(?:[\\p{L}]{2,63}|xn--[a-z0-9-]+)(?![\\p{L}\\p{N}-])|"
          + "\\b(?:[0-9]{1,3}\\.){3}[0-9]{1,3}\\b|\\blocalhost(?=[:/\\s]|$)|"
          + "!?\\[[^\\]\\r\\n]*\\]\\([^)]*\\))",
      Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE);
  private static final Pattern HTML = Pattern.compile("<\\s*(?:/?[a-z][^<>]*|![^<>]*)>", Pattern.CASE_INSENSITIVE);
  private static final Pattern CONTROL = Pattern.compile("[\\p{Cc}&&[^\\t\\r\\n]]");

  static void validate(KnowledgeService.Document document) {
    if (document == null) throw new IllegalArgumentException("Điền đủ tên, nguồn và nội dung tài liệu.");
    requireText(document.title(), 120, "Tên tài liệu");
    requireText(document.source(), 500, "Nguồn tài liệu");
    requireText(document.content(), MAX_CONTENT_LENGTH, "Nội dung");
  }

  private static void requireText(String text, int limit, String field) {
    if (text == null || text.isBlank()) throw new IllegalArgumentException(field + " không được để trống.");
    if (text.length() > limit) throw new IllegalArgumentException(field + " tối đa " + limit + " ký tự.");
    // Match compatibility-width and invisibly split links without rewriting stored text.
    String visible = Normalizer.normalize(text, Normalizer.Form.NFKC)
        .replaceAll("\\p{Cf}", "").replace('\u3002', '.');
    if (LINK.matcher(visible).find() || HTML.matcher(visible).find() || CONTROL.matcher(text).find())
      throw new IllegalArgumentException(field + " chỉ nhận văn bản thuần, không chứa liên kết hoặc mã HTML.");
  }
}
