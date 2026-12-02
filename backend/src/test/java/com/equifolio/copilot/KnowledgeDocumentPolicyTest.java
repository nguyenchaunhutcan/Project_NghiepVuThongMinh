package com.equifolio.copilot;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.jdbc.core.JdbcTemplate;

class KnowledgeDocumentPolicyTest {
  private final JdbcTemplate jdbc = mock(JdbcTemplate.class);
  private final KnowledgeService service = new KnowledgeService(jdbc, new ObjectMapper());

  @Test void acceptsPlainVietnameseAtTheLimitAndBoundsChunkWork() {
    assertEquals(6, service.ingest(7L, new KnowledgeService.Document(
        "Ghi chú", "Sách và ghi chú cá nhân", "ắ".repeat(5000))));
  }

  @Test void rejectsOversizedAndMissingFieldsBeforeAnyDatabaseWork() {
    for (var document : List.of(
        new KnowledgeService.Document("Tên", "Nguồn", "a".repeat(5001)),
        new KnowledgeService.Document("a".repeat(121), "Nguồn", "Nội dung"),
        new KnowledgeService.Document("Tên", "a".repeat(501), "Nội dung"),
        new KnowledgeService.Document(null, "Nguồn", "Nội dung"),
        new KnowledgeService.Document("Tên", " ", "Nội dung"),
        new KnowledgeService.Document("Tên", "Nguồn", null))) {
      assertThrows(IllegalArgumentException.class, () -> service.ingest(7L, document));
    }
    assertThrows(IllegalArgumentException.class, () -> service.ingest(7L, null));
    verifyNoInteractions(jdbc);
  }

  @Test void rejectsLinksAndRichMarkupInEveryFieldBeforeEmbeddingOrDatabaseWork() {
    // An invalid configured URI would fail differently if rejection happened after embed().
    org.springframework.test.util.ReflectionTestUtils.setField(service, "embeddingUrl", ":invalid-uri");
    org.springframework.test.util.ReflectionTestUtils.setField(service, "embeddingModel", "dummy");
    for (String text : List.of(
        "https://example.test", "HTTP://example.test/path", "www.example.com", "example.vn/path",
        "//example.test", "ftp://example.test", "mailto:dummy@example.test", "127.0.0.1:8080",
        "localhost:8080", "[Xem thêm](/tai-lieu)", "<b>Ghi chú</b>", "<script>alert(1)</script>",
        "<!-- ghi chú -->", "https\u200b://example.test", "ｈｔｔｐｓ：／／ｅｘａｍｐｌｅ．ｃｏｍ", "a\u0000b")) {
      for (var document : List.of(
          new KnowledgeService.Document(text, "Nguồn", "Nội dung"),
          new KnowledgeService.Document("Tên", text, "Nội dung"),
          new KnowledgeService.Document("Tên", "Nguồn", text))) {
        var error = assertThrows(IllegalArgumentException.class, () -> service.ingest(7L, document));
        assertTrue(error.getMessage().contains("văn bản thuần"), text);
      }
    }
    verifyNoInteractions(jdbc);
  }

  @Test void preservesNormalTextPunctuationAndLineBreaks() {
    assertDoesNotThrow(() -> KnowledgeDocumentPolicy.validate(new KnowledgeService.Document(
        "Lãi kép & tiết kiệm", "Sách tài chính — chương 2", "Lãi suất: 5.5%/năm.\nGiá < 100 và > 50.\tGhi chú 😀")));
  }
}
