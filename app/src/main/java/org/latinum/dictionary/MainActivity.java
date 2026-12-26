package org.latinum.dictionary;

import android.app.*;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.net.Uri;
import android.graphics.*;
import android.graphics.drawable.GradientDrawable;
import android.os.*;
import android.text.*;
import android.text.method.LinkMovementMethod;
import android.text.style.ClickableSpan;
import android.view.*;
import android.view.inputmethod.*;
import android.widget.*;
import org.json.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.regex.Matcher;

public final class MainActivity extends Activity {
    private static final int LINK_BLUE = 0xff1257b5;
    private static final int INK=0xff193d35, MUTED=0xff596962, RUST=0xff984324, LINE=0xffdeddd1;
    private static final ExecutorService IO = Executors.newSingleThreadExecutor();
    private final Dictionary dictionary = new Dictionary();
    private final ArrayList<String> history = new ArrayList<>();
    private Set<String> targets = Collections.emptySet();
    private String sourceTitle;
    private LinearLayout results;
    private ScrollView scroll;
    private EditText search;
    private LinearLayout searchBar;
    private TextView clear;
    private volatile int generation;

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private TextView label(LinearLayout parent, String value, int size, int color, boolean serif) {
        TextView v = new TextView(this);
        v.setText(value);
        v.setTextSize(size);
        v.setTextColor(color);
        v.setTypeface(serif ? Typeface.SERIF : Typeface.DEFAULT);
        v.setPadding(0,dp(6),0,dp(6));
        v.setLineSpacing(dp(2),1);
        parent.addView(v);
        return v;
    }

    private void section(String title) {
        TextView v = label(results,title.toUpperCase(Locale.ROOT),12,RUST,false);
        v.setTypeface(Typeface.DEFAULT_BOLD);
        v.setLetterSpacing(.13f);
        v.setPadding(0,dp(22),0,dp(8));
    }

    private void rule() {
        View line = new View(this);
        line.setBackgroundColor(LINE);
        results.addView(line,-1,dp(1));
    }

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(20);
        root.setPadding(pad,dp(12),pad,0);
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            root.setOnApplyWindowInsetsListener((v,insets) -> {
                Insets i = insets.getInsets(WindowInsets.Type.systemBars() |
                        WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                v.setPadding(pad+i.left,dp(12)+i.top,pad+i.right,i.bottom);
                return insets;
            });
        }
        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        root.addView(header);
        TextView title = label(header,"Latinum",33,INK,true);
        title.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
        TextView about = label(header,"About",15,INK,false);
        about.setGravity(Gravity.CENTER);
        about.setMinHeight(dp(48));
        about.setMinWidth(dp(56));
        about.setOnClickListener(v -> about());
        TextView subtitle = label(root,"LATIN   /   ENGLISH",12,RUST,false);
        subtitle.setLetterSpacing(.16f);
        subtitle.setPadding(0,0,0,dp(18));

        searchBar = new LinearLayout(this);
        GradientDrawable shape = new GradientDrawable();
        shape.setColor(Color.WHITE);
        shape.setStroke(dp(1),0xffa8b7ae);
        shape.setCornerRadius(dp(12));
        searchBar.setBackground(shape);
        searchBar.setGravity(Gravity.CENTER_VERTICAL);
        root.addView(searchBar,-1,dp(56));
        search = new EditText(this);
        search.setBackground(null);
        search.setSingleLine();
        search.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        search.setImeOptions(EditorInfo.IME_ACTION_SEARCH);
        search.setHint("Search a Latin word");
        search.setHintTextColor(MUTED);
        search.setTextColor(INK);
        search.setPadding(dp(16),0,0,0);
        search.setEnabled(false);
        searchBar.addView(search,new LinearLayout.LayoutParams(0,-1,1));
        clear = label(searchBar,"×",25,MUTED,false);
        clear.setContentDescription("Clear search");
        clear.setGravity(Gravity.CENTER);
        clear.setLayoutParams(new LinearLayout.LayoutParams(dp(52),-1));
        clear.setVisibility(View.GONE);
        clear.setOnClickListener(v -> {
            history.clear();
            search.setText("");
            search.requestFocus();
            getSystemService(InputMethodManager.class).showSoftInput(search,0);
        });
        scroll = new ScrollView(this);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        results = new LinearLayout(this);
        results.setOrientation(LinearLayout.VERTICAL);
        results.setPadding(0,dp(8),0,dp(24));
        scroll.addView(results);
        setContentView(root);
        label(results,"Preparing the offline dictionary…",16,MUTED,false);
        if (saved != null) history.addAll(saved.getStringArrayList("history"));
        search.setOnEditorActionListener((v,id,event) -> { hideKeyboard(); return true; });
        search.addTextChangedListener(new TextWatcher() {
            public void beforeTextChanged(CharSequence s,int start,int count,int after) {}
            public void onTextChanged(CharSequence s,int start,int before,int count) {}
            public void afterTextChanged(Editable s) { lookup(s.toString().trim()); }
        });
        IO.execute(() -> {
            try {
                dictionary.open(getApplicationContext());
                runOnUiThread(() -> {
                    if (isDestroyed()) return;
                    search.setEnabled(true);
                    search.setText(saved == null ? "" : saved.getString("query"));
                    search.setSelection(search.length());
                });
            } catch (Exception e) {
                error("Could not open the dictionary. Check free storage and reopen Latinum.",e);
            }
        });
    }

    private void about() {
        SpannableStringBuilder message = new SpannableStringBuilder(
                "Offline Latin–English dictionary\n\nAdapted from English Wiktionary contributors, 1 December 2026 dump. Latin definitions were filtered and templates simplified. Some entries may be incomplete.\n\n");
        if (sourceTitle == null) {
            browserLink(message,"Latin on English Wiktionary","https://en.wiktionary.org/wiki/Category:Latin_language");
        } else {
            String title = Uri.encode(sourceTitle.replace(' ','_'));
            browserLink(message,sourceTitle + " on English Wiktionary","https://en.wiktionary.org/wiki/"+title+"#Latin");
            message.append("\n\n");
            browserLink(message,"View entry history","https://en.wiktionary.org/w/index.php?title="+title+"&action=history");
        }
        message.append("\n\nDictionary content licensed under\n");
        browserLink(message,"CC BY-SA 4.0","https://creativecommons.org/licenses/by-sa/4.0/");
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle("About Latinum")
            .setMessage(message)
            .setPositiveButton("Close",null).show();
        TextView body = dialog.findViewById(android.R.id.message);
        body.setMovementMethod(LinkMovementMethod.getInstance());
    }

    private void browserLink(SpannableStringBuilder message, String label, String url) {
        int start = message.length();
        message.append(label);
        message.setSpan(new ClickableSpan() {
            @Override public void onClick(View view) {
                try {
                    startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse(url))
                            .addCategory(Intent.CATEGORY_BROWSABLE));
                } catch (ActivityNotFoundException e) {
                    Toast.makeText(MainActivity.this,"No browser available.",Toast.LENGTH_SHORT).show();
                }
            }
            @Override public void updateDrawState(TextPaint paint) {
                paint.setColor(LINK_BLUE);
                paint.setUnderlineText(false);
            }
        },start,message.length(),Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    }

    private void error(String message, Exception e) {
        android.util.Log.e("Latinum",message,e);
        runOnUiThread(() -> {
            results.removeAllViews();
            label(results,message,16,RUST,false);
        });
    }

    @Override public boolean dispatchTouchEvent(MotionEvent event) {
        if (event.getActionMasked() == MotionEvent.ACTION_DOWN && search.hasFocus()) {
            Rect bounds = new Rect();
            if (searchBar.getGlobalVisibleRect(bounds)
                    && !bounds.contains((int) event.getX(), (int) event.getY())) {
                hideKeyboard();
            }
        }
        return super.dispatchTouchEvent(event);
    }

    private void hideKeyboard() {
        getSystemService(InputMethodManager.class).hideSoftInputFromWindow(search.getWindowToken(),0);
        search.clearFocus();
    }

    private void openWord(String word) {
        history.add(search.getText().toString());
        search.setText(word);
        search.setSelection(search.length());
        hideKeyboard();
    }

    private void markWord(SpannableString text, int start, String word) {
        text.setSpan(new ClickableSpan() {
            @Override public void onClick(View view) { openWord(word); }
            @Override public void updateDrawState(TextPaint paint) {
                paint.setColor(LINK_BLUE);
                paint.setUnderlineText(false);
            }
        },start,start+word.length(),Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
    }

    private void setLinkedText(TextView view, SpannableString text) {
        view.setTextIsSelectable(true);
        if (text.getSpans(0,text.length(),ClickableSpan.class).length == 0) return;
        view.setText(text);
        view.setMovementMethod(LinkMovementMethod.getInstance());
    }

    private void link(String word, String caption) {
        TextView v = label(results,caption + "   →",19,LINK_BLUE,true);
        v.setGravity(Gravity.CENTER_VERTICAL);
        v.setMinHeight(dp(50));
        v.setOnClickListener(view -> openWord(word));
        rule();
    }

    private void lookup(String word) {
        sourceTitle = null;
        int id = ++generation;
        clear.setVisibility(search.length()==0 ? View.GONE : View.VISIBLE);
        results.removeAllViews();
        scroll.scrollTo(0,0);
        if (word.isEmpty()) {
            section("Explore");
            label(results,"Search with or without macrons. Try an inflected form to find its base word.",16,MUTED,false);
            link("amō","amō");
            link("rosae","rosae");
            link("bellum","bellum");
            link("amāvī","amāvī");
            link("Rōma","Rōma");
            return;
        }
        IO.execute(() -> {
            if (id != generation) return;
            try {
                Dictionary.Result matches = dictionary.search(word);
                runOnUiThread(() -> {
                    if (generation != id || isDestroyed()) return;
                    try { show(matches); }
                    catch (JSONException e) { error("Could not read this entry.",e); }
                });
            } catch (Exception e) { error("Could not search this dictionary.",e); }
        });
    }

    private void addParadigm(JSONArray paradigm, int index, int count) throws JSONException {
        JSONArray sections = paradigm.getJSONArray(1);
        String name = paradigm.getString(0);
        String caption = count > 1 ? name + "  (" + index + "/" + count + ")" : name;
        TextView toggle = label(results,caption + "   ▾",16,INK,false);
        toggle.setTypeface(Typeface.DEFAULT_BOLD);
        toggle.setBackgroundColor(0xffe3ede6);
        toggle.setGravity(Gravity.CENTER_VERTICAL);
        toggle.setPadding(dp(12),dp(8),dp(12),dp(8));
        toggle.setMinHeight(dp(48));
        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setVisibility(View.GONE);
        results.addView(panel);
        toggle.setOnClickListener(v -> {
            boolean expand = panel.getVisibility() == View.GONE;
            toggle.setText(caption + (expand ? "   ▴" : "   ▾"));
            panel.setVisibility(expand ? View.VISIBLE : View.GONE);
            if (!expand) return;
            hideKeyboard();
            if (panel.getChildCount() == 0) populateParadigm(panel,sections);
            scroll.post(() -> scroll.smoothScrollTo(0, Math.max(0,toggle.getTop()-dp(60))));
        });
    }

    private void populateParadigm(LinearLayout panel, JSONArray sections) {
        LinearLayout body = new LinearLayout(this);
        body.setOrientation(LinearLayout.VERTICAL);
        if (sections.length() > 1) {
            Spinner selector = new Spinner(this);
            List<String> names = new ArrayList<>();
            for (int i=0; i<sections.length(); i++) names.add(sections.optJSONArray(i).optString(0));
            ArrayAdapter<String> adapter = new ArrayAdapter<>(this,android.R.layout.simple_spinner_item,names);
            adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
            selector.setAdapter(adapter);
            selector.setContentDescription("Choose forms");
            panel.addView(selector,-1,dp(52));
            selector.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener() {
                public void onNothingSelected(AdapterView<?> parent) {}
                public void onItemSelected(AdapterView<?> parent, View view, int position, long id) {
                    drawTables(body,sections.optJSONArray(position).optJSONArray(1));
                }
            });
        } else {
            drawTables(body,sections.optJSONArray(0).optJSONArray(1));
        }
        panel.addView(body);
    }

    private void drawTables(LinearLayout body, JSONArray blocks) {
        body.removeAllViews();
        for (int i=0; i<blocks.length(); i++) {
            JSONArray block = blocks.optJSONArray(i);
            for (int r=0; r<block.length(); r++) {
                JSONArray cells = block.optJSONArray(r);
                LinearLayout row = new LinearLayout(this);
                row.setGravity(Gravity.CENTER_VERTICAL);
                row.setBackgroundColor(r==0 ? INK : r%2==0 ? 0xffefeee6 : Color.TRANSPARENT);
                body.addView(row);
                for (int c=0; c<3; c++) {
                    boolean form = r>0 && c>0;
                    TextView cell = label(row,cells.optString(c),form ? 16 : 14,
                            r==0 ? Color.WHITE : c==0 ? MUTED : INK,form);
                    cell.setLayoutParams(new LinearLayout.LayoutParams(0,-2,1));
                    cell.setPadding(dp(6),dp(9),dp(5),dp(9));
                    if (form) {
                        SpannableString text = new SpannableString(cell.getText());
                        Matcher words = Dictionary.FORM_WORD.matcher(text);
                        while (words.find()) {
                            if (targets.contains(words.group())) markWord(text,words.start(),words.group());
                        }
                        setLinkedText(cell,text);
                    }
                    else cell.setTypeface(Typeface.DEFAULT_BOLD);
                }
            }
        }
        label(body,"Variants may include rare or historical forms.",13,MUTED,false);
    }

    private void show(Dictionary.Result matches) throws JSONException {
        sourceTitle = matches.sourceTitle;
        targets = matches.targets;
        for (JSONArray groups : matches.exact) {
            for (int i=0; i<groups.length(); i++) {
                JSONArray group = groups.getJSONArray(i);
                section(group.getString(0));
                label(results,group.getString(1),30,INK,true);
                for (int p=3; p<group.length(); p++) {
                    addParadigm(group.getJSONArray(p),p-2,group.length()-3);
                }
                JSONArray senses = group.getJSONArray(2);
                Set<String> links = new LinkedHashSet<>();
                for (int j=0; j<senses.length(); j++) {
                    JSONArray sense = senses.getJSONArray(j);
                    String prefix = senses.length()>1 ? (j+1)+".  " : "";
                    String description = prefix+sense.getString(0);
                    SpannableString text = new SpannableString(description);
                    for (int n=1; n<sense.length(); n++) {
                        String target = sense.getString(n);
                        if (!targets.contains(target)) continue;
                        links.add(target);
                        int start = description.lastIndexOf(target);
                        if (start >= 0) markWord(text,start,target);
                    }
                    setLinkedText(label(results,description,17,INK,false),text);
                }
                for (String target : links) link(target,"Look up " + target);
                if (links.isEmpty()) rule();
            }
        }
        if (!matches.more.isEmpty()) {
            section("Starts with");
            for (String word : matches.more) link(word,word);
        } else if (matches.exact.isEmpty()) {
            section("No matches");
            label(results,"Try a shorter spelling or the base word.",17,MUTED,false);
        }
    }

    @Override public void onBackPressed() {
        if (history.isEmpty()) super.onBackPressed();
        else {
            search.setText(history.remove(history.size()-1));
            search.setSelection(search.length());
        }
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        state.putString("query",search.getText().toString());
        state.putStringArrayList("history",history);
    }

    @Override protected void onDestroy() {
        generation++;
        IO.execute(dictionary::close);
        super.onDestroy();
    }
}
