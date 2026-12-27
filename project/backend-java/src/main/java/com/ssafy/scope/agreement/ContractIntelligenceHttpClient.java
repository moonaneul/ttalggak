package com.ssafy.scope.agreement;

import com.ssafy.scope.common.ApiException;
import java.io.ByteArrayOutputStream;
import java.net.*;
import java.net.http.*;
import java.nio.ByteBuffer;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

/** Local-only, separate token and route. Never calls the shared five-task gateway. */
@Component @Profile("db")
@ConditionalOnProperty(prefix="app.contract-intelligence", name="enabled", havingValue="true")
public class ContractIntelligenceHttpClient {
    static final int MAX_REQUEST = 256_000, MAX_RESPONSE = 2_000_000;
    private final HttpClient client;
    private final URI endpoint;
    private final String token;
    private final int seconds;

    public ContractIntelligenceHttpClient(
            @Value("${app.contract-intelligence.port:8097}") int port,
            @Value("${CONTRACT_AI_SERVICE_TOKEN:}") String token,
            @Value("${app.contract-intelligence.timeout-seconds:15}") int seconds) {
        if (port < 1024 || port > 65535 || seconds < 1 || seconds > 60 || !token.matches("[A-Za-z0-9_-]{32,128}"))
            throw new IllegalArgumentException("Invalid contract-intelligence local configuration");
        this.token = token;
        this.seconds = seconds;
        endpoint = URI.create("http://127.0.0.1:" + port + "/internal/contract-intelligence/v1/preview");
        client = HttpClient.newBuilder().version(HttpClient.Version.HTTP_1_1).followRedirects(HttpClient.Redirect.NEVER)
                .proxy(new ProxySelector() {
                    @Override public List<Proxy> select(URI uri) { return List.of(Proxy.NO_PROXY); }
                    @Override public void connectFailed(URI uri, SocketAddress address, java.io.IOException error) { }
                }).connectTimeout(Duration.ofSeconds(Math.min(5, seconds))).build();
    }

    public byte[] preview(byte[] exactBody, String sha) {
        if (exactBody.length > MAX_REQUEST) throw new ApiException(413,"CONTRACT_AI_INPUT_TOO_LARGE","입력 크기 한도를 초과했습니다.");
        var request = HttpRequest.newBuilder(endpoint).timeout(Duration.ofSeconds(seconds))
                .header("Content-Type", "application/json; charset=utf-8")
                .header("X-Contract-Token", token).header("X-Request-SHA256", sha)
                .POST(HttpRequest.BodyPublishers.ofByteArray(exactBody)).build();
        var future = client.sendAsync(request, ignored -> new BoundedBody());
        try {
            var response = future.get(seconds, TimeUnit.SECONDS);
            if (response.statusCode() != 200) throw unavailable();
            String contentType = response.headers().firstValue("Content-Type").orElse("");
            if (!contentType.split(";", 2)[0].trim().equalsIgnoreCase("application/json")) throw invalid();
            return response.body();
        } catch (TimeoutException e) {
            future.cancel(true); throw new ApiException(504,"CONTRACT_AI_TIMEOUT","계약서 검토 준비 서비스 응답 시간이 초과되었습니다.");
        } catch (InterruptedException e) {
            future.cancel(true); Thread.currentThread().interrupt(); throw unavailable();
        } catch (ExecutionException e) {
            future.cancel(true);
            for (Throwable cause=e.getCause(); cause!=null; cause=cause.getCause()) {
                if (cause instanceof TooLarge) throw invalid();
                if (cause instanceof HttpTimeoutException) throw new ApiException(504,"CONTRACT_AI_TIMEOUT","계약서 검토 준비 서비스 응답 시간이 초과되었습니다.");
            }
            throw unavailable();
        }
    }

    static ApiException invalid() { return new ApiException(502,"CONTRACT_AI_OUTPUT_INVALID","계약서 검토 응답을 검증하지 못했습니다."); }
    static ApiException unavailable() { return new ApiException(503,"CONTRACT_AI_UNAVAILABLE","계약서 검토 준비 서비스를 사용할 수 없습니다."); }
    private static class TooLarge extends RuntimeException { }
    private static class BoundedBody implements HttpResponse.BodySubscriber<byte[]> {
        private final CompletableFuture<byte[]> result=new CompletableFuture<>();
        private final ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        private Flow.Subscription subscription;
        @Override public CompletionStage<byte[]> getBody(){return result;}
        @Override public void onSubscribe(Flow.Subscription s){subscription=s;s.request(1);}
        @Override public void onNext(List<ByteBuffer> buffers){
            for(var b:buffers){
                if(b.remaining()>MAX_RESPONSE-bytes.size()){subscription.cancel();result.completeExceptionally(new TooLarge());return;}
                byte[] chunk=new byte[b.remaining()];b.get(chunk);bytes.writeBytes(chunk);
            }
            subscription.request(1);
        }
        @Override public void onError(Throwable e){result.completeExceptionally(e);}
        @Override public void onComplete(){result.complete(bytes.toByteArray());}
    }
}
