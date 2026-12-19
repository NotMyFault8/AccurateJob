I keep coming back to the same lesson with this project. The model wasn't the problem, the way I checked it was. I'd spent two weeks tuning XGBoost and the score barely moved, and then one afternoon of looking at the split fixed more than all of that. It's a bit embarrassing, honestly. But I think it's the most useful thing I've learned this year.

If I did it again I'd start with the boring stuff. Look at the data by month. Plot the errors on a map. Ask what the model could possibly know at prediction time and what it couldn't. None of that is exciting, but it's where most of the real problems were hiding.

I also don't love giant feature lists anymore. Temperature, rain, station size and the hour of day did most of the work. Everything after that was small gains that I couldn't really explain, and I'd rather have a model I can explain to someone in two minutes than one that's slightly better and a mystery.

The next thing I want to try is smaller local models for the parts of the city where the global model is bad. I tried a per-station split and it helped at some stations and hurt at others, so the real question is how to decide when to trust the local model. That feels like a statistics problem more than a machine learning one, which is kind of why I like it.
