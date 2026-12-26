package org.latinum.dictionary;

import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import java.io.*;
import java.nio.file.*;
import java.text.Normalizer;
import java.util.*;
import java.util.regex.*;

import org.json.*;

final class Dictionary implements Closeable {
    private SQLiteDatabase db, paradigms;

    void open(Context context) throws IOException {
        db = openAsset(context, "latin", 1);
        paradigms = openAsset(context, "paradigms", 2);
        // Only discard the previous generated cache after the new copy opens.
        new File(context.getNoBackupFilesDir(), "paradigms-20261201-v1.db").delete();
    }

    private SQLiteDatabase openAsset(Context context, String name, int version) throws IOException {
        File file = new File(context.getNoBackupFilesDir(), name + "-20261201-v" + version + ".db");
        if (!file.exists()) {
            File temp = new File(file.getPath() + ".tmp");
            try (InputStream in = context.getAssets().open(name + ".db")) {
                Files.copy(in, temp.toPath(), StandardCopyOption.REPLACE_EXISTING);
            }
            Files.move(temp.toPath(), file.toPath(), StandardCopyOption.REPLACE_EXISTING);
        }
        return SQLiteDatabase.openDatabase(file.getPath(), null, SQLiteDatabase.OPEN_READONLY);
    }

    static String key(String word) {
        return Normalizer.normalize(word.trim().toLowerCase(Locale.ROOT), Normalizer.Form.NFD)
                .replaceAll("[\\u0300-\\u036f]", "").replace("æ","ae").replace("œ","oe");
    }

    static final class Result {
        final List<JSONArray> exact = new ArrayList<>();
        final List<String> more = new ArrayList<>();
        final Set<String> targets = new HashSet<>();
        String sourceTitle;
    }

    static final Pattern FORM_WORD = Pattern.compile("[-\\p{L}\\p{M}]+");

    private void collectForms(JSONArray sections, Set<String> candidates) throws JSONException {
        for (int s=0; s<sections.length(); s++) {
            JSONArray blocks = sections.getJSONArray(s).getJSONArray(1);
            for (int b=0; b<blocks.length(); b++) {
                JSONArray rows = blocks.getJSONArray(b);
                // Skip column headers and row labels.
                for (int r=1; r<rows.length(); r++) {
                    JSONArray cells = rows.getJSONArray(r);
                    for (int col=1; col<cells.length(); col++) {
                        Matcher words = FORM_WORD.matcher(cells.getString(col));
                        while (words.find()) candidates.add(words.group());
                    }
                }
            }
        }
    }

    private void resolveTargets(Result result, String currentKey) throws JSONException {
        Set<String> candidates = new HashSet<>();
        for (JSONArray groups : result.exact) {
            for (int i=0; i<groups.length(); i++) {
                JSONArray group = groups.getJSONArray(i);
                JSONArray senses = group.getJSONArray(2);
                for (int j=0; j<senses.length(); j++) {
                    JSONArray sense = senses.getJSONArray(j);
                    for (int n=1; n<sense.length(); n++) candidates.add(sense.getString(n));
                }
                for (int p=3; p<group.length(); p++) {
                    collectForms(group.getJSONArray(p).getJSONArray(1), candidates);
                }
            }
        }
        Map<String,List<String>> spellings = new HashMap<>();
        for (String candidate : candidates) {
            String k = key(candidate);
            if (!k.isEmpty() && !k.equals(currentKey)) {
                spellings.computeIfAbsent(k, ignored -> new ArrayList<>()).add(candidate);
            }
        }
        // Resolve exact hits in batches on the search worker, below SQLite's bind limit.
        List<String> keys = new ArrayList<>(spellings.keySet());
        for (int start=0; start<keys.size(); start+=500) {
            String[] args = keys.subList(start,Math.min(start+500,keys.size())).toArray(new String[0]);
            String params = String.join(",", Collections.nCopies(args.length,"?"));
            try (Cursor c = db.rawQuery("SELECT DISTINCT k FROM words WHERE k IN ("+params+")",args)) {
                while (c.moveToNext()) result.targets.addAll(spellings.get(c.getString(0)));
            }
        }
    }

    Result search(String word) throws JSONException {
        Result result = new Result();
        String k = key(word);
        if (k.isEmpty()) return result;
        try (Cursor c = db.rawQuery("SELECT title,data FROM words WHERE k=?",
                new String[]{k})) {
            while (c.moveToNext()) {
                JSONArray groups = new JSONArray(c.getString(1));
                try (Cursor p = paradigms.rawQuery("SELECT idx,caption,data FROM paradigms WHERE title=? ORDER BY rowid",
                        new String[]{c.getString(0)})) {
                    while (p.moveToNext()) {
                        groups.getJSONArray(p.getInt(0)).put(new JSONArray()
                                .put(p.getString(1)).put(new JSONArray(p.getString(2))));
                    }
                }
                String title = c.getString(0);
                if (result.sourceTitle == null || word.equals(title)) result.sourceTitle = title;
                if (word.equals(title)) result.exact.add(0, groups);
                else result.exact.add(groups);
            }
        }
        resolveTargets(result,k);
        try (Cursor c = db.rawQuery("SELECT title FROM words WHERE k>? AND k<? ORDER BY k,title LIMIT 24",
                new String[]{k,k+"\uDBFF\uDFFF"})) {
            while (c.moveToNext()) result.more.add(c.getString(0));
        }
        return result;
    }

    public void close() {
        if (db != null) db.close();
        if (paradigms != null) paradigms.close();
    }
}
