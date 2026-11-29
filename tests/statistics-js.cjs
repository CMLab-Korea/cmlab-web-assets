const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function readSnapshot(file, globalKey, hook) {
    const script = fs.readFileSync(path.join(__dirname, '..', 'data', file), 'utf8');
    const window = {};
    vm.runInNewContext(script, { window });
    let called = false;
    const withCallback = {
        [hook]: value => {
            called = true;
            assert.equal(value, withCallback[globalKey]);
        },
    };
    vm.runInNewContext(script, { window: withCallback });
    assert.ok(called);
    assert.equal(JSON.stringify(window[globalKey]), JSON.stringify(withCallback[globalKey]));
    return window[globalKey];
}

const publication = readSnapshot('publication-stats.js', 'CMLAB_PUBLICATION_STATS', 'cmlabStatsApply');
assert.equal(publication.schema_version, 2);
assert.equal(publication.total, publication.conference + publication.journal);
assert.ok(Number.isSafeInteger(publication.under_review_or_preprints));
assert.ok(!Object.hasOwn(publication, 'preprint'));

const scholar = readSnapshot('scholar-stats.js', 'CMLAB_SCHOLAR_STATS', 'cmlabScholarStatsApply');
assert.ok(Number.isSafeInteger(scholar.citations));
assert.ok(Number.isSafeInteger(scholar.h_index));
console.log('Publication and Scholar JavaScript contracts passed.');
