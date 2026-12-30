source "https://rubygems.org"

# The site builder. Pinned exactly: the build the pipeline checks is the build the reader is
# served, and a floating Jekyll would make a green pipeline mean nothing about the output.
gem "jekyll", "4.4.1"

# The decimal arithmetic Liquid loads while it renders. Ruby 4.0 dropped `bigdecimal` from the
# bundled default gems, so a build under Ruby 4.0 raises `LoadError: cannot load such file --
# bigdecimal` unless the gem is declared here; Ruby 3.3 still ships one as a default gem, and a
# default gem is not the gem the lockfile names. Pinned exactly, like the builder: the same
# `bigdecimal` is the one the build loads on every Ruby the site is built with.
gem "bigdecimal", "4.1.3"
