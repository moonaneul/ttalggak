package com.ssafy.scope.consultation;
import java.net.*;
import java.net.http.*;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.*;
import java.util.concurrent.Flow;
import java.nio.ByteBuffer;
import java.io.ByteArrayOutputStream;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import org.springframework.context.annotation.Profile;
@Component @Profile("db")
public class AiConsultHttpClient {
    public record Reply(int httpStatus,byte[] body,String modelName) {
        public Reply(int status, byte[] body) { this(status, body, null); }

        public boolean canContainV3Envelope() {
            return switch (httpStatus) {
                case 200, 422, 502, 503, 504 -> true;
                default -> false;
            };
        }

        public boolean statusMatchesV3Outcome(String failureCode) {
            return (httpStatus == 200) == (failureCode == null);
        }
    }
    public static class CallFailure extends RuntimeException {
        public final String code;
        CallFailure(String code){super(code);this.code=code;}
    }
    private final HttpClient client;
    private final URI endpoint;
    private final String token;
    private final int seconds;
    public AiConsultHttpClient(@Value("${app.ai.base-url}")String base,@Value("${app.ai.service-token:}")String token,@Value("${app.ai.timeout-seconds:30}")int seconds){
        URI uri=URI.create(base);if(!List.of("http","https").contains(uri.getScheme())||uri.getHost()==null||uri.getUserInfo()!=null||uri.getRawQuery()!=null||uri.getRawFragment()!=null||!(uri.getPath().isEmpty()||uri.getPath().equals("/"))||seconds<1||seconds>120)throw new IllegalArgumentException("Invalid internal AI configuration");
        this.endpoint=uri.resolve("/internal/v3/analyses");this.token=token;this.seconds=seconds;
        client=HttpClient.newBuilder().followRedirects(HttpClient.Redirect.NEVER).connectTimeout(Duration.ofSeconds(Math.min(5,seconds))).build();
    }
    public Reply execute(byte[] exactBody,String hash){
        if(token.isBlank())throw new CallFailure("AI_SERVICE_NOT_CONFIGURED");
        var request=HttpRequest.newBuilder(endpoint).timeout(Duration.ofSeconds(seconds)).header("Content-Type","application/json; charset=utf-8").header("X-Internal-Token",token).header("X-Request-SHA256",hash).POST(HttpRequest.BodyPublishers.ofByteArray(exactBody)).build();
        var future=client.sendAsync(request,info->new LimitedBody());
        try {
            var response = future.get(seconds, TimeUnit.SECONDS);
            return new Reply(response.statusCode(), response.body(), inferenceModel(response));
        }
        catch(TimeoutException e){future.cancel(true);throw new CallFailure("MODEL_TIMEOUT");}
        catch(InterruptedException e){future.cancel(true);Thread.currentThread().interrupt();throw new CallFailure("AI_EXECUTION_INTERRUPTED");}
        catch(ExecutionException e){future.cancel(true);String code="MODEL_UNAVAILABLE"; for(Throwable cause=e.getCause();cause!=null;cause=cause.getCause()){if(cause instanceof ResponseTooLarge){code="AI_OUTPUT_INVALID";break;}if(cause instanceof HttpTimeoutException)code="MODEL_TIMEOUT";}throw new CallFailure(code);}
    }
    private static String inferenceModel(HttpResponse<?> response) {
        var headers = response.headers();
        if (response.statusCode() != 200 || !headers.allValues("X-AI-Mode").equals(List.of("inference"))) {
            return null;
        }
        var names = headers.allValues("X-AI-Model");
        return names.size() == 1 && names.get(0).matches("[A-Za-z0-9._:/-]{1,100}") ? names.get(0) : null;
    }

    private static class ResponseTooLarge extends RuntimeException {}
    private static class LimitedBody implements HttpResponse.BodySubscriber<byte[]> {
        private final CompletableFuture<byte[]> body=new CompletableFuture<>();
        private final ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        private Flow.Subscription subscription;
        @Override public CompletionStage<byte[]> getBody(){return body;}
        @Override public void onSubscribe(Flow.Subscription subscription){this.subscription=subscription;subscription.request(1);}
        @Override public void onNext(List<ByteBuffer> buffers){
            for(var b:buffers){if(b.remaining()>262144-bytes.size()){subscription.cancel();body.completeExceptionally(new ResponseTooLarge());return;}byte[] chunk=new byte[b.remaining()];b.get(chunk);bytes.writeBytes(chunk);}
            subscription.request(1);
        }
        @Override public void onError(Throwable error){body.completeExceptionally(error);}
        @Override public void onComplete(){body.complete(bytes.toByteArray());}
    }
}
