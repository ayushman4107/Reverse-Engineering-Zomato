package study.tiffin;
import android.Manifest;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.*;
import android.webkit.*;
import android.widget.*;
import java.io.ByteArrayInputStream;

/** One role per package. No JavaScript/native bridge and no remote navigation. */
public final class Lane extends Activity {
    private WebView web;
    private String origin;
    private GeolocationPermissions.Callback pending;
    private String requesting;
    private boolean rider;
    private LinearLayout offline;
    private boolean allowed(String url) {
        return url != null && (url.equals(origin) || url.startsWith(origin + "/"));
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        String role = getPackageName().substring(getPackageName().lastIndexOf('.')+1);
        rider = "rider".equals(role);
        int port = rider ? 8713 : "restaurant".equals(role) ? 8712 : 8711;
        origin = "http://127.0.0.1:" + port;
        getWindow().setStatusBarColor(Color.rgb(19,61,50));
        FrameLayout root = new FrameLayout(this);
        web = new WebView(this);
        root.addView(web);
        offline = new LinearLayout(this);
        offline.setOrientation(LinearLayout.VERTICAL);
        offline.setGravity(Gravity.CENTER);
        offline.setPadding(48,32,48,32);
        offline.setBackgroundColor(Color.rgb(250,248,241));
        TextView message = new TextView(this);
        message.setTextSize(20);
        message.setTextColor(Color.rgb(19,61,50));
        message.setText("Connect to Tiffin Lane\n\nStart the shared shop on the PC and connect this phone by USB. Check the port mapping for "+port+".");
        offline.addView(message);
        Button retry = new Button(this);
        retry.setText("Try again");
        retry.setOnClickListener(new View.OnClickListener(){
            public void onClick(View v){ open(); }
        });
        offline.addView(retry);
        root.addView(offline);
        setContentView(root);
        WebSettings s=web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setGeolocationEnabled(rider);
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,String url){return !allowed(url);}
            @Override public WebResourceResponse shouldInterceptRequest(WebView v,WebResourceRequest r){
                if(allowed(r.getUrl().toString()))return null;
                return new WebResourceResponse("text/plain","UTF-8",new ByteArrayInputStream(new byte[0]));
            }
            @Override public void onReceivedError(WebView v,WebResourceRequest r,WebResourceError e){
                if(r.isForMainFrame())offline.setVisibility(View.VISIBLE);
            }
        });
        web.setWebChromeClient(new WebChromeClient(){
            @Override public void onGeolocationPermissionsShowPrompt(String site,GeolocationPermissions.Callback cb){
                if(!rider||!origin.equals(site)||pending!=null){cb.invoke(site,false,false);return;}
                if(permitted()){cb.invoke(site,true,false);return;}
                pending=cb;requesting=site;
                requestPermissions(new String[]{Manifest.permission.ACCESS_COARSE_LOCATION,Manifest.permission.ACCESS_FINE_LOCATION},7);
            }
        });
        open();
    }
    private boolean permitted(){
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION)==PackageManager.PERMISSION_GRANTED ||
            checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION)==PackageManager.PERMISSION_GRANTED;
    }
    @Override public void onRequestPermissionsResult(int id,String[] names,int[] results){
        if(id==7&&pending!=null){
            pending.invoke(requesting,permitted(),false);pending=null;
        }else super.onRequestPermissionsResult(id,names,results);
    }
    private void open(){offline.setVisibility(View.GONE);web.loadUrl(origin+"/");}
    @Override protected void onPause(){web.onPause();super.onPause();}
    @Override protected void onResume(){super.onResume();web.onResume();}
    @Override protected void onDestroy(){web.destroy();super.onDestroy();}
}
