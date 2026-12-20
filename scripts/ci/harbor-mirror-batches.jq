# Bound serial full-pull jobs while spreading each part across the catalog.
def harbor_batch_count:
  .images
  | if type != "array" or length < 1 or length > 1000 then
      error("Invalid Harbor mirror inventory size")
    else
      (length / 7 | ceil)
    end;

def harbor_batches:
  [range(harbor_batch_count)];

def harbor_batch_sources($batch):
  harbor_batch_count as $count
  | if $batch >= 0 and $batch < $count then
      .images | to_entries[] | select(.key % $count == $batch) | .value.source
    else
      error("Invalid Harbor mirror batch")
    end;
