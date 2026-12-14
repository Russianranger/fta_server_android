#include "botencountercache.h"
#include <cassert>
#include <iostream>
#include <memory>
#include <thread>

struct State
{
    int count = 0;
    std::shared_ptr<int> lifetime = std::make_shared<int>(1);
};

int main()
{
    Map first;
    Map second;
    auto& a = GetNpcBotEncounterCache<State>(&first, 9, "illidan");
    auto& b = GetNpcBotEncounterCache<State>(&second, 9, "illidan");
    a.count = 7;
    b.count = 11;
    assert(a.count == 7 && b.count == 11);
    auto& mother = GetNpcBotEncounterCache<State>(&first, 6, "mother");
    mother.count = 3;
    std::weak_ptr<int> lifetime = a.lifetime;
    auto generation = GetNpcBotEncounterGeneration(&first, 9);
    ResetNpcBotEncounterCache(&first, 9);
    assert(lifetime.expired());
    assert(GetNpcBotEncounterGeneration(&first, 9) == generation + 1);
    assert(GetNpcBotEncounterCache<State>(&first, 9, "illidan").count == 0);
    assert(mother.count == 3 && b.count == 11);
    // Independently updating maps never mutate a shared container.
    auto update = [](Map* map)
    {
        for (int i = 0; i < 10000; ++i)
        {
            auto& state = GetNpcBotEncounterCache<State>(map, 9, "illidan");
            ++state.count;
            if (i % 7 == 0)
                ResetNpcBotEncounterCache(map, 9);
        }
    };
    std::thread one(update, &first);
    std::thread two(update, &second);
    one.join();
    two.join();
    std::weak_ptr<int> unload;
    {
        Map temporary;
        unload = GetNpcBotEncounterCache<State>(&temporary, 1, "grobbulus").lifetime;
        assert(!unload.expired());
    }
    assert(unload.expired());
    std::cout << "PASS: instance isolation, encounter reset, generation, concurrent maps, map unload\n";
}
