package com.ssafy.scope;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class EnvironmentControllerTest {
    @Test void preventsDevelopmentProbeFromFetchingArbitraryServerUrls() {
        assertThrows(IllegalArgumentException.class, () -> new EnvironmentController("http://169.254.169.254"));
        assertThrows(IllegalArgumentException.class, () -> new EnvironmentController("http://127.0.0.1@evil.example"));
        assertThrows(IllegalArgumentException.class, () -> new EnvironmentController("https://127.0.0.1"));
        assertDoesNotThrow(() -> new EnvironmentController("http://127.0.0.1:8000"));
    }
}
