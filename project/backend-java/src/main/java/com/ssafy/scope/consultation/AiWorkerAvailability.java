package com.ssafy.scope.consultation;

import com.ssafy.scope.common.ApiException;
import org.springframework.context.annotation.Profile;
import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
@Profile("db")
public class AiWorkerAvailability {
    public enum Task {
        CONSULT("consult"), RECOMMEND("recommend"), COMPARE("compare"),
        CHANGE("change"), REVIEW_GUIDE("review-guide");

        private final String property;

        Task(String name) {
            this.property = "app.ai." + name + "-worker.enabled";
        }
    }

    private final Environment environment;

    public AiWorkerAvailability(Environment environment) {
        this.environment = environment;
    }

    // Mirror the workers' @ConditionalOnProperty flags before reserving quota or writing snapshots.
    public void requireEnabled(Task task) {
        if (!enabled("app.ai.worker.enabled") || !enabled(task.property)) {
            throw new ApiException(503, "AI_SERVICE_NOT_CONFIGURED", "지금은 AI 기능을 사용할 수 없어요.");
        }
    }

    private boolean enabled(String property) {
        return "true".equalsIgnoreCase(environment.getProperty(property, "true"));
    }
}
