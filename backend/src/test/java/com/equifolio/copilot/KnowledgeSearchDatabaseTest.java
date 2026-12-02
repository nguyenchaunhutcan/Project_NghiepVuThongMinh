package com.equifolio.copilot;

import static org.junit.jupiter.api.Assertions.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import com.fasterxml.jackson.databind.ObjectMapper;

@EnabledIfEnvironmentVariable(named="EQUIFOLIO_KNOWLEDGE_TEST_URL",matches="jdbc:postgresql:.*")
class KnowledgeSearchDatabaseTest {
    @Test void naturalVietnameseQuestionsRetrieveRelevantChunksWithoutLeakingOtherUsers() {
        String url=System.getenv("EQUIFOLIO_KNOWLEDGE_TEST_URL");
        String user=System.getenv().getOrDefault("DB_USER","postgres"),password=System.getenv().getOrDefault("DB_PASSWORD","postgres");
        var admin=new JdbcTemplate(new DriverManagerDataSource(url,user,password));
        String schema="knowledge_test_"+UUID.randomUUID().toString().replace("-","");
        admin.execute("CREATE SCHEMA "+schema);
        try {
            var jdbc=new JdbcTemplate(new DriverManagerDataSource(url+(url.contains("?")?"&":"?")+"currentSchema="+schema+",public",user,password));
            jdbc.execute("CREATE TABLE vector_store(id UUID PRIMARY KEY,content TEXT,metadata JSONB,embedding vector(1536),search_tsv TSVECTOR)");
            var knowledge=new KnowledgeService(jdbc,new ObjectMapper());
            knowledge.ingest(7L,new KnowledgeService.Document("Quy tắc vàng","Ghi chú về vàng","Vàng miếng SJC và phân bổ tài sản để đa dạng danh mục."));
            knowledge.ingest(8L,new KnowledgeService.Document("Riêng tư","private","Vàng SJC. SECRET_OWNER_8"));
            knowledge.ingest(7L,new KnowledgeService.Document("Tiết kiệm","notes","Khi đáo hạn bật tái tục thì lãi nhập gốc. Tiền gửi tiết kiệm có lãi suất kép."));
            var gold=knowledge.search(7L,"Tỷ trọng Vàng SJC của tôi hiện tại đã hợp lý chưa?");
            assertFalse(gold.isEmpty());assertTrue(gold.stream().anyMatch(s->s.title().equals("Quy tắc vàng")));
            assertTrue(gold.stream().noneMatch(s->s.content().contains("SECRET_OWNER_8")));
            assertEquals("FULL_TEXT",gold.getFirst().retrievalMode());
            assertTrue(knowledge.search(7L,"Cơ chế lãi kép của sổ tiết kiệm hoạt động như thế nào?").stream().anyMatch(s->s.title().equals("Tiết kiệm")));
            assertTrue(knowledge.search(7L,"zxyunknownword").isEmpty());
            assertTrue(knowledge.search(7L,"vậy thì sao").isEmpty());
            assertTrue(knowledge.search(8L,"vàng").stream().noneMatch(s->s.title().equals("Quy tắc vàng")));
        } finally { admin.execute("DROP SCHEMA "+schema+" CASCADE"); }
    }
}
